/* Fixed-argument wrappers for Opus's variadic ctl calls, which Blood can't bind portably
   (variadic arguments travel differently from fixed ones on some ABIs, such as Apple arm64).
   opus_int32 is int on every platform Relay targets. */

typedef struct OpusEncoder OpusEncoder;
typedef struct OpusDecoder OpusDecoder;

int opus_encoder_ctl(OpusEncoder *st, int request, ...);
int opus_decoder_ctl(OpusDecoder *st, int request, ...);

int codec_opus_encoder_set(OpusEncoder *st, int request, int value) {
    return opus_encoder_ctl(st, request, value);
}

int codec_opus_encoder_get(OpusEncoder *st, int request, int *value) {
    return opus_encoder_ctl(st, request, value);
}

int codec_opus_decoder_get(OpusDecoder *st, int request, int *value) {
    return opus_decoder_ctl(st, request, value);
}

/* OPUS_RESET_STATE takes no argument. */
int codec_opus_decoder_reset(OpusDecoder *st) {
    return opus_decoder_ctl(st, 4028);
}
