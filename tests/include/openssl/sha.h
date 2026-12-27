// The macOS hash behind the OpenSSL name, so these tests need no OpenSSL.
#pragma once
#include <CommonCrypto/CommonDigest.h>
#define SHA256(data, bytes, out) CC_SHA256 (data, static_cast<CC_LONG> (bytes), out)
#define SHA256_CTX CC_SHA256_CTX
#define SHA256_Init CC_SHA256_Init
#define SHA256_Update CC_SHA256_Update
#define SHA256_Final CC_SHA256_Final
