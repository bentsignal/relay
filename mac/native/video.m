// What Blood can't reach of macOS video: ScreenCaptureKit and AVFoundation capture, which call an
// Objective-C object back with every picture, and the viewer's window. A capture keeps only its
// newest picture, which Blood takes (relay_grab_take) and encodes with VideoToolbox; the viewer
// shows the compressed frames Blood hands it, decoded by AVSampleBufferDisplayLayer.
#import <AppKit/AppKit.h>
#import <AVFoundation/AVFoundation.h>
#import <CoreMedia/CoreMedia.h>
#import <ScreenCaptureKit/ScreenCaptureKit.h>
#import <os/lock.h>
#include <stdatomic.h>

@interface RelayGrab : NSObject <SCStreamOutput, SCStreamDelegate, AVCaptureVideoDataOutputSampleBufferDelegate>
@end

@implementation RelayGrab {
@public
    os_unfair_lock lock;
    CVPixelBufferRef latest;
    uint64_t count;
    dispatch_semaphore_t ready;
    dispatch_queue_t queue;
    SCStream *stream;
    AVCaptureSession *session;
    atomic_int failed;
}

- (instancetype)init {
    if ((self = [super init])) {
        lock = OS_UNFAIR_LOCK_INIT;
        ready = dispatch_semaphore_create(0);
        queue = dispatch_queue_create("relay.video.grab", DISPATCH_QUEUE_SERIAL);
    }
    return self;
}

- (void)put:(CVPixelBufferRef)pb {
    if (!pb) return;
    CVPixelBufferRetain(pb);
    os_unfair_lock_lock(&lock);
    CVPixelBufferRef old = latest;
    latest = pb;
    count++;
    os_unfair_lock_unlock(&lock);
    if (old) CVPixelBufferRelease(old);
    dispatch_semaphore_signal(ready);
}

- (void)stream:(SCStream *)s didOutputSampleBuffer:(CMSampleBufferRef)sb ofType:(SCStreamOutputType)type {
    if (type != SCStreamOutputTypeScreen || !CMSampleBufferIsValid(sb)) return;
    // Only complete pictures; ScreenCaptureKit also reports idle and blank ones.
    CFArrayRef att = CMSampleBufferGetSampleAttachmentsArray(sb, false);
    if (att && CFArrayGetCount(att) > 0) {
        NSDictionary *info = (__bridge NSDictionary *)CFArrayGetValueAtIndex(att, 0);
        NSNumber *status = info[SCStreamFrameInfoStatus];
        if (status && status.integerValue != SCFrameStatusComplete) return;
    }
    [self put:CMSampleBufferGetImageBuffer(sb)];
}

- (void)stream:(SCStream *)s didStopWithError:(NSError *)e {
    atomic_store(&failed, e.code ? (int)e.code : -1);
    dispatch_semaphore_signal(ready);
}

- (void)captureOutput:(AVCaptureOutput *)o didOutputSampleBuffer:(CMSampleBufferRef)sb fromConnection:(AVCaptureConnection *)c {
    [self put:CMSampleBufferGetImageBuffer(sb)];
}
@end

static NSDictionary *nv12(void) {
    return @{ (id)kCVPixelBufferPixelFormatTypeKey: @(kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange) };
}

// Captures display `display` scaled to `width` x `height`, at most `fps` pictures a second. NULL
// with `status` set when it can't start: ScreenCaptureKit's error, -3801 when the user declined.
void *relay_grab_screen(uint32_t display, uint32_t width, uint32_t height, uint32_t fps, int32_t *status) {
    dispatch_semaphore_t done = dispatch_semaphore_create(0);
    __block SCShareableContent *content = nil;
    __block NSInteger code = 0;
    [SCShareableContent getShareableContentExcludingDesktopWindows:NO onScreenWindowsOnly:YES
                                                 completionHandler:^(SCShareableContent *c, NSError *e) {
        content = c;
        code = e ? e.code : 0;
        dispatch_semaphore_signal(done);
    }];
    if (dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 10 * NSEC_PER_SEC))) { *status = -2; return NULL; }
    if (!content) { *status = code ? (int32_t)code : -1; return NULL; }
    SCDisplay *found = nil;
    for (SCDisplay *d in content.displays) if (d.displayID == display) found = d;
    if (!found) { *status = -3; return NULL; }
    SCContentFilter *filter = [[SCContentFilter alloc] initWithDisplay:found excludingWindows:@[]];
    SCStreamConfiguration *cfg = [SCStreamConfiguration new];
    cfg.width = width;
    cfg.height = height;
    cfg.minimumFrameInterval = CMTimeMake(1, (int32_t)(fps ? fps : 60));
    cfg.pixelFormat = kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange;
    cfg.queueDepth = 4;
    cfg.showsCursor = YES;
    RelayGrab *g = [RelayGrab new];
    g->stream = [[SCStream alloc] initWithFilter:filter configuration:cfg delegate:g];
    NSError *e = nil;
    if (![g->stream addStreamOutput:g type:SCStreamOutputTypeScreen sampleHandlerQueue:g->queue error:&e]) {
        *status = e ? (int32_t)e.code : -1;
        return NULL;
    }
    [g->stream startCaptureWithCompletionHandler:^(NSError *err) {
        code = err ? err.code : 0;
        dispatch_semaphore_signal(done);
    }];
    if (dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 10 * NSEC_PER_SEC))) { *status = -2; return NULL; }
    if (code) { *status = (int32_t)code; return NULL; }
    *status = 0;
    return (__bridge_retained void *)g;
}

// Whether this program may use the camera, as relay_mic_access says for the microphone.
int32_t relay_camera_access(void) { return (int32_t)[AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeVideo]; }
// Asks, and waits up to `wait_s` seconds for the answer: 1 when allowed.
int32_t relay_camera_request(int32_t wait_s) {
    dispatch_semaphore_t done = dispatch_semaphore_create(0);
    __block atomic_int allowed = 0;
    [AVCaptureDevice requestAccessForMediaType:AVMediaTypeVideo completionHandler:^(BOOL granted) {
        atomic_store(&allowed, granted ? 1 : 0);
        dispatch_semaphore_signal(done);
    }];
    dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, (int64_t)wait_s * NSEC_PER_SEC));
    return atomic_load(&allowed);
}

static NSArray<AVCaptureDevice *> *cameras(void) {
    NSArray *types = @[ AVCaptureDeviceTypeBuiltInWideAngleCamera, AVCaptureDeviceTypeExternal, AVCaptureDeviceTypeContinuityCamera ];
    return [AVCaptureDeviceDiscoverySession discoverySessionWithDeviceTypes:types mediaType:AVMediaTypeVideo
                                                                   position:AVCaptureDevicePositionUnspecified].devices;
}

// The cameras, one per line as "uid<tab>name", into `buf`. Returns the length it needs.
int32_t relay_cameras(char *buf, int32_t size) {
    NSMutableString *all = [NSMutableString string];
    for (AVCaptureDevice *d in cameras()) [all appendFormat:@"%@\t%@\n", d.uniqueID, d.localizedName];
    const char *text = all.UTF8String;
    int32_t n = (int32_t)strlen(text);
    if (buf && size > 0) { strncpy(buf, text, (size_t)size); buf[size - 1] = 0; }
    return n;
}

// Captures the camera `uid` (NUL-terminated); as relay_grab_screen.
void *relay_grab_camera(const char *uid, int32_t *status) {
    AVCaptureDevice *device = [AVCaptureDevice deviceWithUniqueID:@(uid)];
    if (!device) { *status = -3; return NULL; }
    NSError *e = nil;
    AVCaptureDeviceInput *input = [AVCaptureDeviceInput deviceInputWithDevice:device error:&e];
    if (!input) { *status = e ? (int32_t)e.code : -1; return NULL; }
    RelayGrab *g = [RelayGrab new];
    AVCaptureVideoDataOutput *output = [AVCaptureVideoDataOutput new];
    output.videoSettings = nv12();
    output.alwaysDiscardsLateVideoFrames = YES;
    [output setSampleBufferDelegate:g queue:g->queue];
    g->session = [AVCaptureSession new];
    if ([g->session canSetSessionPreset:AVCaptureSessionPreset1280x720]) g->session.sessionPreset = AVCaptureSessionPreset1280x720;
    if (![g->session canAddInput:input] || ![g->session canAddOutput:output]) { *status = -4; return NULL; }
    [g->session addInput:input];
    [g->session addOutput:output];
    [g->session startRunning];
    *status = 0;
    return (__bridge_retained void *)g;
}

// The newest picture since the last one taken, waiting up to `wait_ms`; NULL when there is none.
// Release it with CFRelease. `seen` keeps the count of the last one taken.
CVPixelBufferRef relay_grab_take(void *handle, int32_t wait_ms, uint64_t *seen) {
    RelayGrab *g = (__bridge RelayGrab *)handle;
    os_unfair_lock_lock(&g->lock);
    BOOL fresh = g->count != *seen;
    os_unfair_lock_unlock(&g->lock);
    if (!fresh && wait_ms > 0) dispatch_semaphore_wait(g->ready, dispatch_time(DISPATCH_TIME_NOW, (int64_t)wait_ms * NSEC_PER_MSEC));
    CVPixelBufferRef pb = NULL;
    os_unfair_lock_lock(&g->lock);
    if (g->count != *seen && g->latest) {
        pb = CVPixelBufferRetain(g->latest);
        *seen = g->count;
    }
    os_unfair_lock_unlock(&g->lock);
    return pb;
}

// The error that stopped the capture, or 0 while it runs.
int32_t relay_grab_failed(void *handle) { return atomic_load(&((__bridge RelayGrab *)handle)->failed); }

void relay_grab_stop(void *handle) {
    RelayGrab *g = (__bridge_transfer RelayGrab *)handle;
    if (g->stream) {
        dispatch_semaphore_t done = dispatch_semaphore_create(0);
        [g->stream stopCaptureWithCompletionHandler:^(NSError *e) { (void)e; dispatch_semaphore_signal(done); }];
        dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 5 * NSEC_PER_SEC));
    }
    if (g->session) [g->session stopRunning];
    os_unfair_lock_lock(&g->lock);
    CVPixelBufferRef last = g->latest;
    g->latest = NULL;
    os_unfair_lock_unlock(&g->lock);
    if (last) CVPixelBufferRelease(last);
}

// ---------------------------------------------------------------- The viewer

@interface RelayVideoView : NSView
@end

@implementation RelayVideoView
- (BOOL)acceptsFirstResponder { return YES; }
- (void)mouseDown:(NSEvent *)e {
    if (e.clickCount == 2) [self.window toggleFullScreen:nil];
}
- (void)keyDown:(NSEvent *)e {
    // Esc leaves full screen.
    if (e.keyCode == 53 && (self.window.styleMask & NSWindowStyleMaskFullScreen)) [self.window toggleFullScreen:nil];
    else [super keyDown:e];
}
@end

@interface RelayViewer : NSObject <NSWindowDelegate>
@end

@implementation RelayViewer {
@public
    NSWindow *window;
    AVSampleBufferDisplayLayer *layer;
    atomic_int closed;
    atomic_int full;
    // 0 waiting for the main thread, 1 the window is being made, 2 given up on.
    atomic_int making;
}
- (void)windowWillClose:(NSNotification *)n { atomic_store(&closed, 1); }
- (void)windowDidEnterFullScreen:(NSNotification *)n { atomic_store(&full, 1); }
- (void)windowDidExitFullScreen:(NSNotification *)n { atomic_store(&full, 0); }
@end

// Opens a viewer window titled `title`, sized for `width` x `height` pictures. The main thread must
// be running AppKit's loop; NULL when it doesn't get to it within 3 s (the engine is quitting).
void *relay_view_open(const char *title, uint32_t width, uint32_t height) {
    RelayViewer *v = [RelayViewer new];
    NSString *name = @(title);
    dispatch_semaphore_t made = dispatch_semaphore_create(0);
    dispatch_block_t make = ^{
        int expected = 0;
        if (!atomic_compare_exchange_strong(&v->making, &expected, 1)) return;
        NSRect screen = NSScreen.mainScreen.visibleFrame;
        CGFloat w = width ? width : 1280, h = height ? height : 720;
        CGFloat scale = MIN(1.0, MIN(screen.size.width * 0.8 / w, screen.size.height * 0.8 / h));
        NSRect frame = NSMakeRect(0, 0, w * scale, h * scale);
        NSWindowStyleMask style = NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskResizable | NSWindowStyleMaskMiniaturizable;
        v->window = [[NSWindow alloc] initWithContentRect:frame styleMask:style backing:NSBackingStoreBuffered defer:NO];
        v->window.releasedWhenClosed = NO;
        v->window.title = name;
        v->window.delegate = v;
        v->window.collectionBehavior = NSWindowCollectionBehaviorFullScreenPrimary;
        v->window.backgroundColor = NSColor.blackColor;
        RelayVideoView *view = [[RelayVideoView alloc] initWithFrame:frame];
        view.wantsLayer = YES;
        v->layer = [AVSampleBufferDisplayLayer new];
        v->layer.videoGravity = AVLayerVideoGravityResizeAspect;
        v->layer.backgroundColor = CGColorGetConstantColor(kCGColorBlack);
        view.layer = v->layer;
        v->window.contentView = view;
        [v->window center];
        [v->window makeKeyAndOrderFront:nil];
        [v->window makeFirstResponder:view];
        [NSApp activateIgnoringOtherApps:YES];
        dispatch_semaphore_signal(made);
    };
    if ([NSThread isMainThread]) make();
    else {
        dispatch_async(dispatch_get_main_queue(), make);
        if (dispatch_semaphore_wait(made, dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC))) {
            int expected = 0;
            if (atomic_compare_exchange_strong(&v->making, &expected, 2)) return NULL;
            // The main thread is making it now.
            dispatch_semaphore_wait(made, DISPATCH_TIME_FOREVER);
        }
    }
    return (__bridge_retained void *)v;
}

// Shows a compressed frame at once. 1 when the layer failed and was reset, so it needs a keyframe.
int32_t relay_view_show(void *handle, CMSampleBufferRef sample) {
    RelayViewer *v = (__bridge RelayViewer *)handle;
    CFArrayRef att = CMSampleBufferGetSampleAttachmentsArray(sample, true);
    if (att && CFArrayGetCount(att) > 0) {
        CFMutableDictionaryRef d = (CFMutableDictionaryRef)CFArrayGetValueAtIndex(att, 0);
        CFDictionarySetValue(d, kCMSampleAttachmentKey_DisplayImmediately, kCFBooleanTrue);
    }
    AVSampleBufferVideoRenderer *r = v->layer.sampleBufferRenderer;
    if (r.status == AVQueuedSampleBufferRenderingStatusFailed) {
        [r flush];
        return 1;
    }
    [r enqueueSampleBuffer:sample];
    return 0;
}

// Bit 0: the user closed the window. Bit 1: it is full screen.
int32_t relay_view_state(void *handle) {
    RelayViewer *v = (__bridge RelayViewer *)handle;
    return atomic_load(&v->closed) | atomic_load(&v->full) << 1;
}

// Closes the window, if still open, and frees the viewer. Without waiting: when the engine quits,
// its main thread is waiting for this task to end.
void relay_view_close(void *handle) {
    RelayViewer *v = (__bridge_transfer RelayViewer *)handle;
    dispatch_async(dispatch_get_main_queue(), ^{
        v->window.delegate = nil;
        [v->window close];
        [v->layer.sampleBufferRenderer flushWithRemovalOfDisplayedImage:YES completionHandler:nil];
    });
}
