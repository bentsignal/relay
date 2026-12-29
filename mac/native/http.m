// Downloads over HTTPS with macOS's own client, which brings the certificates and proxy settings with
// it: what Blood can't do itself. A download is read like a file, in pieces, as they arrive.
#import <Foundation/Foundation.h>
#include <stdint.h>
#include <string.h>

@interface RelayFetch : NSObject <NSURLSessionDataDelegate>
@end

@implementation RelayFetch {
@public
    NSURLSession *session;
    NSCondition *lock;
    NSMutableData *waiting;
    int32_t status;
    // An NSURLError code, when it failed.
    int32_t error;
    BOOL answered, done;
}
- (void)URLSession:(NSURLSession *)s dataTask:(NSURLSessionDataTask *)t didReceiveResponse:(NSURLResponse *)r completionHandler:(void (^)(NSURLSessionResponseDisposition))go {
    [lock lock];
    status = [r isKindOfClass:[NSHTTPURLResponse class]] ? (int32_t)((NSHTTPURLResponse *)r).statusCode : 0;
    answered = YES;
    [lock broadcast];
    [lock unlock];
    go(NSURLSessionResponseAllow);
}
- (void)URLSession:(NSURLSession *)s dataTask:(NSURLSessionDataTask *)t didReceiveData:(NSData *)data {
    [lock lock];
    [waiting appendData:data];
    [lock broadcast];
    [lock unlock];
}
- (void)URLSession:(NSURLSession *)s task:(NSURLSessionTask *)t didCompleteWithError:(NSError *)e {
    [lock lock];
    if (e) error = (int32_t)e.code ?: -1;
    answered = YES;
    done = YES;
    [lock broadcast];
    [lock unlock];
}
@end

// Starts fetching `url`, following redirects, and waits for the answer. NULL when it failed; then
// `error` holds the NSURLError code. Otherwise `status` holds the HTTP status.
void *relay_http_open(const char *url, int32_t *status, int32_t *error) {
    *status = 0;
    *error = 0;
    NSURL *u = [NSURL URLWithString:@(url)];
    if (!u) { *error = -1000; return NULL; }
    RelayFetch *f = [RelayFetch new];
    f->lock = [NSCondition new];
    f->waiting = [NSMutableData new];
    NSURLSessionConfiguration *c = [NSURLSessionConfiguration ephemeralSessionConfiguration];
    c.timeoutIntervalForRequest = 30;
    c.HTTPAdditionalHeaders = @{@"User-Agent": @"Relay"};
    NSOperationQueue *q = [NSOperationQueue new];
    q.maxConcurrentOperationCount = 1;
    f->session = [NSURLSession sessionWithConfiguration:c delegate:f delegateQueue:q];
    [[f->session dataTaskWithURL:u] resume];
    [f->lock lock];
    while (!f->answered) [f->lock wait];
    BOOL failed = f->error != 0 && f->status == 0;
    *status = f->status;
    *error = f->error;
    [f->lock unlock];
    if (failed) {
        [f->session invalidateAndCancel];
        return NULL;
    }
    return (__bridge_retained void *)f;
}

// Reads up to `size` bytes into `buf`, waiting for them: how many, 0 at the end, -1 when the
// download broke off (`relay_http_error` says why).
int64_t relay_http_read(void *handle, uint8_t *buf, int64_t size) {
    RelayFetch *f = (__bridge RelayFetch *)handle;
    [f->lock lock];
    while (f->waiting.length == 0 && !f->done) [f->lock wait];
    int64_t n = (int64_t)MIN((NSUInteger)size, f->waiting.length);
    if (n > 0) {
        memcpy(buf, f->waiting.bytes, (size_t)n);
        [f->waiting replaceBytesInRange:NSMakeRange(0, (NSUInteger)n) withBytes:NULL length:0];
    } else if (f->error != 0) {
        n = -1;
    }
    [f->lock unlock];
    return n;
}

int32_t relay_http_error(void *handle) { return ((__bridge RelayFetch *)handle)->error; }

void relay_http_close(void *handle) {
    RelayFetch *f = (__bridge_transfer RelayFetch *)handle;
    [f->session invalidateAndCancel];
}
