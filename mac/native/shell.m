// What Blood can't do for AppKit: an object for the menu bar item's menu to call, and the run loop
// that delivers its clicks. The engine pumps the loop from its main thread and reads what was
// chosen. Also starting programs, which needs an argv of C strings, and starting at login.
#import <AppKit/AppKit.h>
#import <AVFoundation/AVFoundation.h>
#import <ServiceManagement/ServiceManagement.h>
#include <crt_externs.h>
#include <fcntl.h>
#include <spawn.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <unistd.h>

// libSystem has it, without a header.
extern int responsibility_spawnattrs_setdisclaim(posix_spawnattr_t *attr, int disclaim);

static _Atomic int32_t chosen;

@interface RelayMenuTarget : NSObject
@end

@implementation RelayMenuTarget
- (void)open:(id)sender { (void)sender; atomic_store(&chosen, 1); }
- (void)quit:(id)sender { (void)sender; atomic_store(&chosen, 2); }
@end

// A Quit from elsewhere (an AppleScript, Activity Monitor) stops Relay as its menu's Quit does, in
// good order; logging out or shutting down ends it at once.
@interface RelayAppDelegate : NSObject <NSApplicationDelegate>
@end

@implementation RelayAppDelegate
- (NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication *)sender {
    (void)sender;
    NSAppleEventDescriptor *e = [[NSAppleEventManager sharedAppleEventManager] currentAppleEvent];
    if ([e paramDescriptorForKeyword:kAEQuitReason]) return NSTerminateNow;
    atomic_store(&chosen, 2);
    return NSTerminateCancel;
}

// Opening Relay from the Finder, Spotlight or Launchpad while the engine runs reaches the engine,
// which LaunchServices counts as the app: it opens the window, as the menu's Open does.
- (BOOL)applicationShouldHandleReopen:(NSApplication *)sender hasVisibleWindows:(BOOL)visible {
    (void)sender;
    (void)visible;
    atomic_store(&chosen, 1);
    return NO;
}
@end

static NSStatusItem *item;
static RelayMenuTarget *target;
static RelayAppDelegate *delegate;

// Starts AppKit as a program with no Dock icon. 0 when not on the main thread, which AppKit needs.
int32_t relay_shell_start(void) {
    if (![NSThread isMainThread]) {
        fprintf(stderr, "relay: AppKit needs the main thread; no menu bar item\n");
        return 0;
    }
    [NSApplication sharedApplication];
    [NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory];
    delegate = [RelayAppDelegate new];
    NSApp.delegate = delegate;
    [NSApp finishLaunching];
    // With no window of its own, AppKit would offer the engine up for quiet termination and App Nap.
    NSProcessInfo *info = [NSProcessInfo processInfo];
    info.automaticTerminationSupportEnabled = NO;
    [info disableAutomaticTermination:@"Relay routes sound"];
    static id activity;
    activity = [info beginActivityWithOptions:NSActivityUserInitiatedAllowingIdleSystemSleep | NSActivityLatencyCritical reason:@"Relay routes sound"];
    return 1;
}

// Shows the menu bar item: `open` and `quit` are its menu's two entries.
void relay_menubar_show(const char *tip, const char *open, const char *quit) {
    if (item) return;
    target = [RelayMenuTarget new];
    item = [[NSStatusBar systemStatusBar] statusItemWithLength:NSSquareStatusItemLength];
    // The cable between two jacks from Relay's icon (menubar.png and @2x in the app's Resources),
    // or a system symbol for an engine run outside the app.
    NSImage *image = [NSImage imageNamed:@"menubar"];
    if (!image) image = [NSImage imageWithSystemSymbolName:@"waveform.circle" accessibilityDescription:@(tip)];
    image.accessibilityDescription = @(tip);
    [image setTemplate:YES];
    item.button.image = image;
    item.button.toolTip = @(tip);
    NSMenu *menu = [NSMenu new];
    NSMenuItem *o = [[NSMenuItem alloc] initWithTitle:@(open) action:@selector(open:) keyEquivalent:@""];
    o.target = target;
    [menu addItem:o];
    [menu addItem:[NSMenuItem separatorItem]];
    NSMenuItem *q = [[NSMenuItem alloc] initWithTitle:@(quit) action:@selector(quit:) keyEquivalent:@"q"];
    q.target = target;
    [menu addItem:q];
    item.menu = menu;
}

void relay_menubar_remove(void) {
    if (!item) return;
    [[NSStatusBar systemStatusBar] removeStatusItem:item];
    item = nil;
}

// Runs AppKit's events for up to `ms`; returns what the menu chose meanwhile: 1 open, 2 quit, 0 nothing.
int32_t relay_shell_pump(int32_t ms) {
    NSDate *until = [NSDate dateWithTimeIntervalSinceNow:ms / 1000.0];
    while (atomic_load(&chosen) == 0) {
        @autoreleasepool {
            NSEvent *e = [NSApp nextEventMatchingMask:NSEventMaskAny untilDate:until inMode:NSDefaultRunLoopMode dequeue:YES];
            if (!e) break;
            [NSApp sendEvent:e];
        }
    }
    return atomic_exchange(&chosen, 0);
}

// Starts the app bundle's program in front, with `arg` when it isn't empty, as a copy of its own:
// LaunchServices counts the engine, the bundle's program, as the app, and would only bring that
// forward. The copy gets this program's RELAY_ settings, so a test copy's window finds its own engine.
int32_t relay_open_app(const char *path, const char *arg) {
    NSURL *url = [NSURL fileURLWithPath:@(path)];
    NSWorkspaceOpenConfiguration *c = [NSWorkspaceOpenConfiguration configuration];
    c.activates = YES;
    c.createsNewApplicationInstance = YES;
    if (arg[0]) c.arguments = @[@(arg)];
    NSMutableDictionary *env = [NSMutableDictionary dictionary];
    [[[NSProcessInfo processInfo] environment] enumerateKeysAndObjectsUsingBlock:^(NSString *k, NSString *v, BOOL *stop) {
        (void)stop;
        if ([k hasPrefix:@"RELAY_"]) env[k] = v;
    }];
    c.environment = env;
    [[NSWorkspace sharedWorkspace] openApplicationAtURL:url configuration:c completionHandler:^(NSRunningApplication *app, NSError *error) {
        (void)app;
        if (error) fprintf(stderr, "relay: couldn't open %s: %s\n", path, error.localizedDescription.UTF8String);
    }];
    return 1;
}

// Starts `path` with up to two arguments (empty ones end the list) and doesn't wait. Its pid, or 0.
// In a session of its own, so that it outlives this program and whatever started it.
static int32_t spawn_setsid(const char *path, const char *a, const char *b, int disclaim) {
    pid_t pid = 0;
    char *argv[4] = {(char *)path, a[0] ? (char *)a : NULL, a[0] && b[0] ? (char *)b : NULL, NULL};
    posix_spawnattr_t attr;
    posix_spawnattr_init(&attr);
    posix_spawnattr_setflags(&attr, POSIX_SPAWN_SETSID);
    if (disclaim) responsibility_spawnattrs_setdisclaim(&attr, 1);
    int r = posix_spawn(&pid, path, NULL, &attr, argv, *_NSGetEnviron());
    posix_spawnattr_destroy(&attr);
    return r == 0 ? pid : 0;
}

int32_t relay_spawn(const char *path, const char *a, const char *b) { return spawn_setsid(path, a, b, 0); }

// As relay_spawn, and the program answers for itself instead of for this one. macOS judges a
// program's privacy settings (Local Network above all) by the process responsible for it, and once
// that process ends, by the program itself: the engine, Relay.app's own program, is then Relay.
int32_t relay_spawn_apart(const char *path, const char *a, const char *b) { return spawn_setsid(path, a, b, 1); }

// Starts `path` with the arguments in `args`, one per line, and doesn't wait. Its pid, or 0.
int32_t relay_spawn_list(const char *path, const char *args) {
    char *copy = strdup(args);
    char *argv[32] = {(char *)path};
    int n = 1;
    for (char *line = strtok(copy, "\n"); line && n < 31; line = strtok(NULL, "\n")) argv[n++] = line;
    argv[n] = NULL;
    pid_t pid = 0;
    int r = posix_spawn(&pid, path, NULL, NULL, argv, *_NSGetEnviron());
    free(copy);
    return r == 0 ? pid : 0;
}

// The user's caches folder, ~/Library/Caches, into `out`. Its length, or 0.
int32_t relay_caches_dir(char *out, int32_t size) {
    NSArray *dirs = NSSearchPathForDirectoriesInDomains(NSCachesDirectory, NSUserDomainMask, YES);
    if (dirs.count == 0) return 0;
    const char *s = [dirs[0] fileSystemRepresentation];
    size_t n = strlen(s);
    if ((int32_t)n >= size) return 0;
    memcpy(out, s, n + 1);
    return (int32_t)n;
}

// Waits for `pid` to end: its exit status, or -1.
int32_t relay_wait(int32_t pid) {
    int status = 0;
    if (waitpid(pid, &status, 0) != pid) return -1;
    return WIFEXITED(status) ? WEXITSTATUS(status) : -1;
}

// Becomes the program at `path`, with no arguments. Returns only when it can't.
int32_t relay_exec(const char *path) {
    char *argv[2] = {(char *)path, NULL};
    execv(path, argv);
    return 0;
}

// Starts this program again in place with `name` set to `value`. Returns only when it can't.
int32_t relay_exec_with_env(const char *name, const char *value) {
    char path[4096];
    uint32_t size = sizeof path;
    if (_NSGetExecutablePath(path, &size) != 0) return 0;
    setenv(name, value, 1);
    execv(path, *_NSGetArgv());
    return 0;
}

// Opens `path` to read and write, made for this user alone when new. Here because open's mode is a
// variadic argument, which a call from Blood doesn't pass where Apple silicon looks for it.
int32_t relay_open_private(const char *path) { return open(path, O_RDWR | O_CREAT | O_CLOEXEC, 0600); }

// Whether `pid` is running.
int32_t relay_pid_alive(int32_t pid) { return pid > 0 && kill(pid, 0) == 0 ? 1 : 0; }

// Brings this program's window to the front: shown again when hidden or in the Dock, and focused.
void relay_activate_self(void) {
    dispatch_async(dispatch_get_main_queue(), ^{
        [NSApp unhide:nil];
        NSWindow *main = nil;
        for (NSWindow *w in NSApp.windows) {
            // A window in the Dock can't become main until it is back.
            if (!(w.styleMask & NSWindowStyleMaskTitled) || !(w.isVisible || w.isMiniaturized)) continue;
            if (w.isMiniaturized) [w deminiaturize:nil];
            if (!main) main = w;
        }
        [main makeKeyAndOrderFront:nil];
        [NSApp activateIgnoringOtherApps:YES];
    });
}

// Brings another program forward, shown again when hidden. 0 when it isn't running.
int32_t relay_activate_pid(int32_t pid) {
    NSRunningApplication *a = [NSRunningApplication runningApplicationWithProcessIdentifier:pid];
    if (!a) return 0;
    if (a.hidden) [a unhide];
    // Since macOS 14 an app comes forward only when the one in front lets it.
    if (NSApp) [NSApp yieldActivationToApplication:a];
    return [a activateWithOptions:NSApplicationActivateAllWindows] ? 1 : 0;
}

// 1 when the Mac is set to dark appearance.
int32_t relay_dark_mode(void) {
    NSString *style = [[NSUserDefaults standardUserDefaults] stringForKey:@"AppleInterfaceStyle"];
    return [style caseInsensitiveCompare:@"Dark"] == NSOrderedSame ? 1 : 0;
}

// 1 when one of this program's windows fills the screen. On the main thread only.
int32_t relay_window_full_screen(void) {
    for (NSWindow *w in NSApp.windows) {
        if (w.isVisible && (w.styleMask & NSWindowStyleMaskFullScreen)) return 1;
    }
    return 0;
}

// The name this Mac goes by on the network, as Sharing settings show it, into `out`.
int32_t relay_computer_name(char *out, int32_t size) {
    NSString *name = [[NSHost currentHost] localizedName];
    if (!name || size <= 0) return 0;
    return [name getCString:out maxLength:(NSUInteger)size encoding:NSUTF8StringEncoding] ? 1 : 0;
}

void relay_set_env(const char *name, const char *value) { setenv(name, value, 1); }

// Whether this program may record: 0 not asked yet, 1 restricted, 2 denied, 3 allowed. Opening an
// input before it was asked blocks inside Core Audio until the user answers, so the engine asks
// first, without waiting, and opens once allowed.
int relay_mic_access(void) { return (int)[AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeAudio]; }
void relay_mic_request(void) { [AVCaptureDevice requestAccessForMediaType:AVMediaTypeAudio completionHandler:^(BOOL granted) { (void)granted; }]; }

// The icon Finder shows for `path`, drawn `px` pixels square into `out` as straight RGBA. 0 when
// there is none. Safe off the main thread: it draws into a bitmap of its own.
int32_t relay_icon_rgba(const char *path, int32_t px, uint8_t *out) {
    @autoreleasepool {
        if (px <= 0) return 0;
        NSImage *icon = [[NSWorkspace sharedWorkspace] iconForFile:@(path)];
        if (!icon) return 0;
        NSRect r = NSMakeRect(0, 0, px, px);
        CGImageRef image = [icon CGImageForProposedRect:&r context:nil hints:nil];
        if (!image) return 0;
        CGColorSpaceRef rgb = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
        CGContextRef c = CGBitmapContextCreate(out, px, px, 8, (size_t)px * 4, rgb, kCGImageAlphaPremultipliedLast | kCGBitmapByteOrder32Big);
        CGColorSpaceRelease(rgb);
        if (!c) return 0;
        CGContextClearRect(c, CGRectMake(0, 0, px, px));
        CGContextSetInterpolationQuality(c, kCGInterpolationHigh);
        CGContextDrawImage(c, CGRectMake(0, 0, px, px), image);
        CGContextRelease(c);
        for (int32_t i = 0; i < px * px; i++) {
            uint8_t *p = out + i * 4;
            if (p[3] != 0 && p[3] != 255) {
                p[0] = (uint8_t)((p[0] * 255 + p[3] / 2) / p[3]);
                p[1] = (uint8_t)((p[1] * 255 + p[3] / 2) / p[3]);
                p[2] = (uint8_t)((p[2] * 255 + p[3] / 2) / p[3]);
            }
        }
        return 1;
    }
}

// Opens a URL, such as a pane of System Settings. 0 when nothing opened it.
int32_t relay_open_url(const char *text) {
    NSURL *url = [NSURL URLWithString:@(text)];
    if (!url) return 0;
    return [[NSWorkspace sharedWorkspace] openURL:url] ? 1 : 0;
}

// Starting at login: the launch agent in Contents/Library/LaunchAgents, which System Settings lists
// under Login Items as Relay. 1 on, 2 waiting for the user to allow it there, 0 off.
static NSString *const login_plist = @"io.github.bentsignal.relay.login.plist";

int32_t relay_login_item(void) {
    @autoreleasepool {
        switch ([SMAppService agentServiceWithPlistName:login_plist].status) {
            case SMAppServiceStatusEnabled: return 1;
            case SMAppServiceStatusRequiresApproval: return 2;
            default: return 0;
        }
    }
}

// Turns it on or off; then as `relay_login_item`. When macOS wants the user to allow it, Login Items opens.
int32_t relay_set_login_item(int32_t on) {
    @autoreleasepool {
        SMAppService *s = [SMAppService agentServiceWithPlistName:login_plist];
        NSError *error = nil;
        BOOL ok = on ? [s registerAndReturnError:&error] : [s unregisterAndReturnError:&error];
        if (!ok) fprintf(stderr, "relay: login item: %s\n", error.localizedDescription.UTF8String);
        if (on && s.status == SMAppServiceStatusRequiresApproval) [SMAppService openSystemSettingsLoginItems];
        return relay_login_item();
    }
}
