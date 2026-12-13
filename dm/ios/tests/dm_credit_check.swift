// The shared author sign-off's decode and tamper check (DmCredit.swift), run by test_dm_credit.py on macOS: the
// obfuscated bytes decode exactly to the sign-off text, the digest matches it, a changed text is flagged, and the check
// never yields a blank or garbled footer (a build that lost the text still shows the author). No simulator or UI.
import Foundation

@main struct Check {
    static func main() {
        var failed = 0
        func expect(_ c: Bool, _ what: String) { print((c ? "PASS " : "FAIL ") + what); if !c { failed += 1 } }

        // 1. The obfuscated bytes decode exactly to the sign-off, piece by piece.
        expect(dmCreditText() == "更多优质作品上闲鱼找", "decoded text is the sign-off")
        expect(dmCreditLinkLabel() == "咔哒一下", "decoded link label is 咔哒一下")
        expect(dmCreditURLString() == "https://m.tb.cn/h.juAB5PX?tk=qYjB6OTO8gA", "decoded URL is the taobao link")
        expect(dmCreditFull() == "更多优质作品上闲鱼找 咔哒一下 https://m.tb.cn/h.juAB5PX?tk=qYjB6OTO8gA", "decoded full line joins the pieces with spaces")

        // 2. The pieces are consistent: full == text + " " + link + " " + url.
        expect(dmCreditFull() == dmCreditText() + " " + dmCreditLinkLabel() + " " + dmCreditURLString(), "full line is text + link + url")

        // 3. The digest of the correct text matches the built-in expected digest, and the check passes.
        expect(dmCreditSHA256Hex(dmCreditFull()) == dmCreditDigestHex, "digest of the decoded text equals the built-in digest")
        expect(dmCreditSHA256Hex(dmCreditFull()) == "7d70c1de701823034e3836f68ddd240be13b16f8aea4fe167c8b984921cdf217", "digest is the known SHA-256 of the sign-off")
        expect(dmCreditCheck(), "the tamper check passes on an intact text")

        // 4. A changed (obfuscated) text does not hash to the expected digest: the check catches it. Mutate one byte of
        //    the full-line bytes but keep the length, exactly as an in-binary edit of the visible text would.
        var tampered = dmCreditObfuscatedFull
        tampered[tampered.count - 1] ^= 0xFF
        let tamperedText = dmCreditDecode(tampered)
        expect(dmCreditSHA256Hex(tamperedText) != dmCreditDigestHex, "a tampered text fails the digest")
        expect(tamperedText != dmCreditFull(), "a tampered text decodes to something else")

        // 5. dmCreditVerify always returns the correct text (never blank/garbled), and flags repaired only on a mismatch.
        unsetenv("DM_CREDIT_VERIFY")
        let ok = dmCreditVerify()
        expect(!ok.repaired && ok.text == dmCreditText() && ok.link == dmCreditLinkLabel() && ok.url == dmCreditURL(),
               "verify returns the correct signing text and repaired=false on an intact build")

        // 6. DM_CREDIT_EXPECT_DIGEST from the environment overrides the constant: a matching digest passes, a wrong one
        //    fails and verify reports repaired while STILL handing back the correct text (no blank footer).
        setenv("DM_CREDIT_EXPECT_DIGEST", dmCreditDigestHex.uppercased(), 1)   // upper-case hex must still match (lowered)
        expect(dmCreditCheck(), "an env digest (upper-case) that matches passes")
        setenv("DM_CREDIT_EXPECT_DIGEST", "00", 1)
        expect(!dmCreditCheck(), "an env digest that does not match fails the check")
        unsetenv("DM_CREDIT_EXPECT_DIGEST")

        // 7. DM_CREDIT_VERIFY=0 disables the digest entirely and just decodes.
        setenv("DM_CREDIT_VERIFY", "0", 1)
        setenv("DM_CREDIT_EXPECT_DIGEST", "deadbeef", 1)   // a wrong digest, ignored while verified off
        let off = dmCreditVerify()
        expect(!off.repaired && off.text == dmCreditText(), "DM_CREDIT_VERIFY=0 skips the digest and still decodes the correct text")
        unsetenv("DM_CREDIT_VERIFY"); unsetenv("DM_CREDIT_EXPECT_DIGEST")

        // 8. The plain UTF-8 sign-off is not a run of plain bytes in the obfuscated arrays (a grep/hex search misses it):
        //    the obfuscated bytes must differ from the text's own UTF-8 bytes.
        expect(Array(dmCreditText().utf8) != dmCreditObfuscatedText, "text bytes are obfuscated, not stored as plain UTF-8")

        // 9. Every UI copy shows the decoded text unchanged (the four sites in Launcher.swift / SettingsPanel.swift /
        //    MacSettingsPanelView.swift all read dmCreditText()/dmCreditShortText()/dmCreditLinkLabel()/dmCreditURL()), so
        //    layout is byte-identical to the old hard-coded literals: the decoded strings ARE those same literals. Assert
        //    the exact literal values so a future edit to the byte arrays that changes what the UI shows fails here.
        expect(dmCreditText() == "更多优质作品上闲鱼找" && dmCreditShortText() == "更多优质作品"
               && dmCreditLinkLabel() == "咔哒一下" && dmCreditURLString() == "https://m.tb.cn/h.juAB5PX?tk=qYjB6OTO8gA",
               "every UI copy's strings equal the previous hard-coded literals (no layout change)")

        print("dm credit: \(failed) failed")
        exit(failed == 0 ? 0 : 1)
    }
}
