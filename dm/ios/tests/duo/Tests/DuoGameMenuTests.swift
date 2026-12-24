import XCTest
@testable import DuoHarness

final class DuoGameMenuTests: XCTestCase {
    func testMenuLabelsAcceptLaunchAndEnvFilePayloads() {
        let words = ["更多设置见启动界面", "手柄布局", "触控", "由 env.txt 固定", "截图", "金手指", "全部金手指", "重载", "退出游戏"]
        for separator in ["\n", "\\n"] {
            let payload = words.joined(separator: separator)
            XCTAssertEqual(GameMenuText.allCases.map { GameMenuText.line($0, in: payload) }, words)
        }
        // Older front ends keep their translations and fall back to Easy Chinese for newer entries.
        let six = Array(words.prefix(6))
        for separator in ["\n", "\\n"] {
            let payload = six.joined(separator: separator)
            XCTAssertEqual(GameMenuText.allCases.map { GameMenuText.line($0, in: payload) }, six + ["全部金手指", "重载", "退出游戏"])
        }
        let five = Array(words.prefix(5))
        for separator in ["\n", "\\n"] {
            let payload = five.joined(separator: separator)
            XCTAssertEqual(GameMenuText.allCases.map { GameMenuText.line($0, in: payload) }, five + ["金手指", "全部金手指", "重载", "退出游戏"])
        }
        let four = Array(words.prefix(4))
        for separator in ["\n", "\\n"] {
            let payload = four.joined(separator: separator)
            XCTAssertEqual(GameMenuText.allCases.map { GameMenuText.line($0, in: payload) }, four + ["截图", "金手指", "全部金手指", "重载", "退出游戏"])
        }
    }

    func testMissingMenuLabelsKeepTheirEnglishFallbacks() {
        let defaults = ["更多设置见启动界面", "手柄布局", "触控", "由 env.txt 固定", "截图", "金手指", "全部金手指", "重载", "退出游戏"]
        XCTAssertEqual(GameMenuText.allCases.map { GameMenuText.line($0, in: nil) }, defaults)
        let partial = "Plus de réglages\n \t\nTactile"
        XCTAssertEqual(GameMenuText.allCases.map { GameMenuText.line($0, in: partial) },
                       ["更多设置见启动界面", "手柄布局", "触控", "由 env.txt 固定", "截图", "金手指", "全部金手指", "重载", "退出游戏"])
        let legacy = "更多设置见启动界面\\n手柄布局"
        XCTAssertEqual(GameMenuText.allCases.map { GameMenuText.line($0, in: legacy) },
                       ["更多设置见启动界面", "手柄布局", "触控", "由 env.txt 固定", "截图", "金手指", "全部金手指", "重载", "退出游戏"])
    }
}
