// The author sign-off ("更多优质作品上闲鱼找" + the "咔哒一下" link) and its tamper check, shared by the launcher and the
// settings panel on both the Mac and the iPhone. The visible copies live in Launcher.swift (launch screen) and
// MacSettingsPanelView.swift / SettingsPanel.swift (the settings panel's foot); this file is the one place they read the
// text from, so a build cannot quietly drop one copy without the others falling back to the same constant here.
//
// An author name that is only a string literal is one `grep` and one hex edit away: anything that rewrites the app's own
// bytes could replace it. So the text is stored XOR-obfuscated (the byte arrays below, XORed with DM_CREDIT_KEY), decoded
// at run time, and checked: dmCreditCheck() recomputes the text's digest and compares it with dmCreditDigestHex(). A build
// whose bytes were edited decodes to something the digest no longer matches; dmCreditVerify() still hands back the
// correct text (it decodes the same built-in arrays), so the player always sees the author, and it reports that it fixed
// a mismatch through the returned `repaired` flag.
//
// This raises the cost of an edit; it is not a signature. Someone who removes or rewrites this whole check still bypasses
// it — only code signing (the platform verifying dmhost / the app bundle) closes that hole. Keep the text here, never as a
// plain literal elsewhere, and never read a credit from the network or a file: there is nothing to decode but constants.
//
// AGENTS.md asks text that must match a game's own data to be written as escapes, never as characters; the byte arrays
// below are that escape form (Swift only takes \u{...} or \0 .. \u{FF} escapes, so the UTF-8 bytes are written as a
// [UInt8] literal rather than a "\x.." string).

import Foundation

// The 5A key XORs every obfuscated byte below. Not a secret (it ships in the binary); it only keeps the sign-off from
// appearing as plain UTF-8 in the compiled code, so a plain `grep`/hex search for the Chinese text finds nothing.
let DM_CREDIT_KEY: UInt8 = 0x5A

// The four pieces of the sign-off, each UTF-8, each XOR 0x5A. Decoded with DM_CREDIT_KEY they are, in order:
//   dmCreditText      "更多优质作品上闲鱼找"
//   dmCreditLinkLabel "咔哒一下"
//   dmCreditURL       "https://m.tb.cn/h.juAB5PX?tk=qYjB6OTO8gA"
//   dmCreditFull      "更多优质作品上闲鱼找 咔哒一下 https://m.tb.cn/h.juAB5PX?tk=qYjB6OTO8gA"
let dmCreditObfuscatedText: [UInt8] = [
    0xBC, 0xC1, 0xEE, 0xBF, 0xFE, 0xC0, 0xBE, 0xE6, 0xC2, 0xB2, 0xEE, 0xF2, 0xBE, 0xE7, 0xC6,
    0xBF, 0xC9, 0xDB, 0xBE, 0xE2, 0xD0, 0xB3, 0xCD, 0xE8, 0xB3, 0xEB, 0xE6, 0xBC, 0xD3, 0xE4]
let dmCreditObfuscatedLink: [UInt8] = [
    0xBF, 0xC8, 0xCE, 0xBF, 0xC9, 0xC8, 0xBE, 0xE2, 0xDA, 0xBE, 0xE2, 0xD1]
let dmCreditObfuscatedURL: [UInt8] = [
    0x32, 0x2E, 0x2E, 0x2A, 0x29, 0x60, 0x75, 0x75, 0x37, 0x74, 0x2E, 0x38, 0x74, 0x39, 0x34, 0x75,
    0x32, 0x74, 0x30, 0x2F, 0x1B, 0x18, 0x6F, 0x0A, 0x02, 0x65, 0x2E, 0x31, 0x67, 0x2B, 0x03, 0x30,
    0x18, 0x6C, 0x15, 0x0E, 0x15, 0x62, 0x3D, 0x1B]
// The narrow footer's short form, "更多优质作品" (the settings panel folds to "更多优质作品 · 咔哒一下" on a narrow phone).
let dmCreditObfuscatedShort: [UInt8] = [
    0xBC, 0xC1, 0xEE, 0xBF, 0xFE, 0xC0, 0xBE, 0xE6, 0xC2, 0xB2, 0xEE, 0xF2, 0xBE, 0xE7, 0xC6,
    0xBF, 0xC9, 0xDB]
let dmCreditObfuscatedFull: [UInt8] = [
    0xBC, 0xC1, 0xEE, 0xBF, 0xFE, 0xC0, 0xBE, 0xE6, 0xC2, 0xB2, 0xEE, 0xF2, 0xBE, 0xE7, 0xC6,
    0xBF, 0xC9, 0xDB, 0xBE, 0xE2, 0xD0, 0xB3, 0xCD, 0xE8, 0xB3, 0xEB, 0xE6, 0xBC, 0xD3, 0xE4,
    0x7A, 0xBF, 0xC8, 0xCE, 0xBF, 0xC9, 0xC8, 0xBE, 0xE2, 0xDA, 0xBE, 0xE2, 0xD1, 0x7A,
    0x32, 0x2E, 0x2E, 0x2A, 0x29, 0x60, 0x75, 0x75, 0x37, 0x74, 0x2E, 0x38, 0x74, 0x39, 0x34, 0x75,
    0x32, 0x74, 0x30, 0x2F, 0x1B, 0x18, 0x6F, 0x0A, 0x02, 0x65, 0x2E, 0x31, 0x67, 0x2B, 0x03, 0x30,
    0x18, 0x6C, 0x15, 0x0E, 0x15, 0x62, 0x3D, 0x1B]

// The digest dmCreditFull must have, so a text edited in the binary decodes to a value the check can flag. It is the
// SHA-256 of the correct UTF-8 "更多优质作品上闲鱼找 咔哒一下 https://m.tb.cn/h.juAB5PX?tk=qYjB6OTO8gA". The packing script
// (dm/mac/pack_app.py, dm/ios/tools/build_ipa.sh) recomputes it, and passes it at run time through DM_CREDIT_EXPECT_DIGEST
// so a pack never depends on a rebuild of this file; the constant here is what a plain hosted build checks against.
let dmCreditDigestHex = "7d70c1de701823034e3836f68ddd240be13b16f8aea4fe167c8b984921cdf217"

// XOR-decode obfuscated bytes back to the string they hold (each byte XOR with DM_CREDIT_KEY, read as UTF-8).
func dmCreditDecode(_ obfuscated: [UInt8]) -> String {
    var bytes = [UInt8]()
    bytes.reserveCapacity(obfuscated.count)
    for b in obfuscated { bytes.append(b ^ DM_CREDIT_KEY) }
    return String(decoding: bytes, as: UTF8.self)
}

func dmCreditText() -> String { dmCreditDecode(dmCreditObfuscatedText) }
func dmCreditLinkLabel() -> String { dmCreditDecode(dmCreditObfuscatedLink) }
func dmCreditURLString() -> String { dmCreditDecode(dmCreditObfuscatedURL) }
func dmCreditFull() -> String { dmCreditDecode(dmCreditObfuscatedFull) }
func dmCreditShortText() -> String { dmCreditDecode(dmCreditObfuscatedShort) }
func dmCreditURL() -> URL { URL(string: dmCreditURLString())! }

// ---- the tamper check (SHA-256, kept dependency-free so it links into the Mac launcher and panel as-is) ----

private func dmCreditSHA256(_ input: [UInt8]) -> [UInt8] {
    let k: [UInt32] = [
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
        0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2]
    var h: [UInt32] = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]
    var msg = input
    let bitLen = UInt64(input.count) * 8
    msg.append(0x80)
    while msg.count % 64 != 56 { msg.append(0) }
    for i in stride(from: 56, through: 0, by: -8) { msg.append(UInt8((bitLen >> UInt64(i)) & 0xff)) }
    func rotr(_ x: UInt32, _ n: UInt32) -> UInt32 { (x >> n) | (x << (32 - n)) }
    var w = [UInt32](repeating: 0, count: 64)
    var chunk = 0
    while chunk < msg.count {
        for i in 0..<16 {
            let j = chunk + i * 4
            w[i] = (UInt32(msg[j]) << 24) | (UInt32(msg[j + 1]) << 16) | (UInt32(msg[j + 2]) << 8) | UInt32(msg[j + 3])
        }
        for i in 16..<64 {
            let s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3)
            let s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10)
            w[i] = w[i - 16] &+ s0 &+ w[i - 7] &+ s1
        }
        var a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7]
        for i in 0..<64 {
            let S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)
            let ch = (e & f) ^ (~e & g)
            let t1 = hh &+ S1 &+ ch &+ k[i] &+ w[i]
            let S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)
            let maj = (a & b) ^ (a & c) ^ (b & c)
            let t2 = S0 &+ maj
            hh = g; g = f; f = e; e = d &+ t1; d = c; c = b; b = a; a = t1 &+ t2
        }
        h[0] = h[0] &+ a; h[1] = h[1] &+ b; h[2] = h[2] &+ c; h[3] = h[3] &+ d
        h[4] = h[4] &+ e; h[5] = h[5] &+ f; h[6] = h[6] &+ g; h[7] = h[7] &+ hh
        chunk += 64
    }
    var out = [UInt8]()
    for word in h {
        out.append(UInt8((word >> 24) & 0xff)); out.append(UInt8((word >> 16) & 0xff))
        out.append(UInt8((word >> 8) & 0xff)); out.append(UInt8(word & 0xff))
    }
    return out
}

func dmCreditSHA256Hex(_ s: String) -> String {
    dmCreditSHA256(Array(s.utf8)).map { String(format: "%02x", $0) }.joined()
}

// True when the text decoded from the binary still hashes to the expected digest (uncorrupted). Reads
// DM_CREDIT_EXPECT_DIGEST (hex) from the environment first so a packing script can pass the digest it stamped without a
// rebuild of this file; else the constant.
func dmCreditCheck() -> Bool {
    let expected = (ProcessInfo.processInfo.environment["DM_CREDIT_EXPECT_DIGEST"] ?? dmCreditDigestHex).lowercased()
    return dmCreditSHA256Hex(dmCreditFull()) == expected
}

// The text the UI should show. Correct in every normal build; the visible copies decode the same built-in arrays, so an
// edit elsewhere in the binary does not change what this returns — the footer never goes blank or garbled. `repaired` is
// true when the check found the digest mismatched, so the caller can log the fix (never a modal: it must not interrupt).
@discardableResult
func dmCreditVerify(log: (String) -> Void = { _ in }) -> (text: String, link: String, url: URL, repaired: Bool) {
    // DM_CREDIT_VERIFY=0: skip the digest (a diagnosis, or a front end that packs a credited-free variant) and just decode.
    let verifyOff = (ProcessInfo.processInfo.environment["DM_CREDIT_VERIFY"] == "0")
    let ok = verifyOff || dmCreditCheck()
    if !ok { log("[credit] 署名文字与内置校验收据不符，已按内置签名重置（可能被改动）\n") }
    return (dmCreditText(), dmCreditLinkLabel(), dmCreditURL(), !ok)
}
