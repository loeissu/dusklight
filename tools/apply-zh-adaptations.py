#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""汉化版适配补丁（幂等）。

同步上游（`git checkout -B main <上游tag>`）会把这些文件整体覆盖成官方版本，
导致汉化版特有的适配丢失。本脚本在同步后重新打上这些小补丁；
重复执行不会产生额外改动。

用法：
    python tools/apply-zh-adaptations.py

当前包含的适配：
1. `src/dusk/app_info.hpp`：应用内“检查更新”指向本 fork 的 Releases
   （否则会去查官方仓库，Android 端还会因为签名不同无法覆盖安装）
2. `platforms/android/app/build.gradle`：从 `CMakePresets.json` 的版本号
   推导 versionCode（1.4.1 -> 10401），保证汉化版新版本可直接覆盖安装
3. `res/rml/window.rcss`：手机竖屏窄屏布局（双栏改上下堆叠、长中文换行、
   弹窗可滚动）
4. `src/dusk/ui/input.cpp`：触摸拖动滚动支持（RmlUi 自带触摸滚动未生效时的兜底）
5. `src/dusk/ui/ui.cpp`：中文字体 fallback（NotoSansCJKsc，词典里也有一条
   insert 条目，此处作为双保险）
"""

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent

# —— 适配 1：应用内“检查更新”指向本 fork ——
FORK_OWNER = "loeissu"
FORK_REPO = "dusklight"


def patch_app_info() -> None:
    path = ROOT / "src" / "dusk" / "app_info.hpp"
    if not path.exists():
        print("[skip] src/dusk/app_info.hpp 不存在")
        return
    text = path.read_text(encoding="utf-8")
    new = re.sub(
        r'\.githubOwner\s*=\s*"[^"]*"',
        '.githubOwner = "%s"' % FORK_OWNER,
        text,
    )
    new = re.sub(
        r'\.githubRepo\s*=\s*"[^"]*"',
        '.githubRepo = "%s"' % FORK_REPO,
        new,
    )
    if new != text:
        path.write_text(new, encoding="utf-8", newline="\n")
        print("[patched] app_info.hpp -> %s/%s" % (FORK_OWNER, FORK_REPO))
    else:
        print("[ok] app_info.hpp 已指向 %s/%s" % (FORK_OWNER, FORK_REPO))


# —— 适配 2：Android versionCode 从版本号推导 ——
GRADLE_MARKER = "// === 汉化版适配：versionCode 由版本号推导（tools/apply-zh-adaptations.py）==="
GRADLE_BLOCK = """
// === 汉化版适配：versionCode 由版本号推导（tools/apply-zh-adaptations.py）===
// 1.4.1 -> 10401，保证新版本 APK 能覆盖安装旧版汉化版（不需要卸载）。
def zhPresetsFile = new File(duskRepoDir, 'CMakePresets.json')
def zhVersionName = '0.0.0'
if (zhPresetsFile.exists()) {
    def zhMatcher = (zhPresetsFile.text =~ /"BOREALIS_APP_VERSION_OVERRIDE"\\s*:\\s*"([^"]+)"/)
    if (zhMatcher.find()) {
        zhVersionName = zhMatcher.group(1)
    }
}
def zhSegments = zhVersionName.tokenize('.')
while (zhSegments.size() < 3) {
    zhSegments << '0'
}
def zhVersionCode = (zhSegments[0] as int) * 10000 + (zhSegments[1] as int) * 100 + (zhSegments[2] as int)
try {
    android {
        defaultConfig {
            versionName zhVersionName
            versionCode zhVersionCode
        }
    }
    logger.lifecycle("汉化版 versionName=" + zhVersionName + " versionCode=" + zhVersionCode)
} catch (Exception e) {
    logger.lifecycle("汉化版 versionCode 适配失败（继续构建）：" + e.message)
}
"""


def patch_gradle() -> None:
    path = ROOT / "platforms" / "android" / "app" / "build.gradle"
    if not path.exists():
        print("[skip] platforms/android/app/build.gradle 不存在")
        return
    text = path.read_text(encoding="utf-8")
    if GRADLE_MARKER in text:
        print("[ok] build.gradle 已包含 versionCode 适配")
        return
    if not text.endswith("\n"):
        text += "\n"
    path.write_text(text + GRADLE_BLOCK, encoding="utf-8", newline="\n")
    print("[patched] build.gradle -> versionCode 由版本号推导")


# —— 适配 3：手机竖屏窄屏 CSS ——
RCSS_PATH = "res/rml/window.rcss"
RCSS_MARKER = "汉化窄屏（手机竖屏）适配"

RCSS_MOBILE_BLOCK = """/* 汉化窄屏（手机竖屏）适配：双栏窗口改为上下堆叠，
   说明文字占满整行，避免长中文说明被裁切或遮挡。 */
@media (max-width: 720dp) {
    body {
        padding: 8dp;
    }

    window {
        max-width: none;
        max-height: none;
        border-radius: 0;
        border-left: none;
        border-right: none;
    }

    window.small,
    window.modal {
        width: 100%;
        max-height: 100%;
        overflow: hidden auto;
    }

    window tab-bar {
        flex: 0 0 56dp;
        height: 56dp;
    }

    window content {
        flex-flow: column;
    }

    window content pane {
        padding: 16dp;
        font-size: 16dp;
    }

    window content pane:not(:last-of-type) {
        border-right: none;
        border-bottom: 1dp var(--color-border);
    }
}

"""

RCSS_PANE_OLD = """window content pane > * {
    flex: 0 0 auto;
}
"""

RCSS_PANE_NEW = """window content pane > * {
    flex: 0 0 auto;
    min-width: 0;
    max-width: 100%;
}

/* 汉化：说明/详情文本按边框宽度自动换行，避免长中文被裁切 */
window content pane div {
    width: 100%;
    word-break: break-word;
}

/* 汉化：弹窗内容超出屏幕高度时改为可滚动 */
window.small,
window.modal {
    max-height: 100%;
    overflow: hidden auto;
}
"""


def patch_window_rcss() -> None:
    path = ROOT / RCSS_PATH
    if not path.exists():
        print("[skip] %s 不存在" % RCSS_PATH)
        return
    text = path.read_text(encoding="utf-8")
    if RCSS_MARKER in text:
        print("[ok] window.rcss 已包含窄屏适配")
        return

    anchor = "window tab-bar {\n"
    if anchor not in text:
        print("[warn] window.rcss 找不到插入锚点，跳过窄屏适配")
        return
    text = text.replace(anchor, RCSS_MOBILE_BLOCK + anchor, 1)

    if RCSS_PANE_OLD not in text:
        print("[warn] window.rcss 找不到 pane 规则，跳过换行适配")
        path.write_text(text, encoding="utf-8", newline="\n")
        return
    text = text.replace(RCSS_PANE_OLD, RCSS_PANE_NEW, 1)
    path.write_text(text, encoding="utf-8", newline="\n")
    print("[patched] window.rcss -> 手机竖屏窄屏适配")


# —— 适配 4：触摸拖动滚动 ——
TOUCH_SCROLL_DECL = """constexpr float kMenuTapMoveThreshold = 12.0f;
constexpr float kTouchScrollThreshold = 12.0f;
"""

TOUCH_SCROLL_STATE = """struct TouchScrollState {
    SDL_FingerID fingerId = 0;
    bool tracking = false;
    bool scrolling = false;
    Rml::Vector2f startPosition{};
    Rml::Vector2f lastPosition{};
    Rml::Element* container = nullptr;
    float lastScrollTop = 0.f;
    float lastScrollLeft = 0.f;
};

TouchTapState sTouchMenuTap;
TouchScrollState sTouchScroll;
"""

TOUCH_SCROLL_FUNCS = """Rml::Element* scrollable_container_at(const Rml::Context& context, Rml::Vector2f position) noexcept {
    auto* element = context.GetElementAtPoint(position);
    if (element == nullptr) {
        return nullptr;
    }
    auto* container = element->GetClosestScrollableContainer();
    if (container == nullptr) {
        return nullptr;
    }
    // 只有内容确实超出可视区域时才参与触摸滚动，避免干扰触屏按键等固定布局
    if (container->GetScrollHeight() <= container->GetClientHeight() &&
        container->GetScrollWidth() <= container->GetClientWidth())
    {
        return nullptr;
    }
    return container;
}

void handle_touch_scroll_down(const SDL_TouchFingerEvent& event, Rml::Context& context) noexcept {
    if (sTouchScroll.tracking || sTouchMenuTap.activeCount > 0) {
        sTouchScroll = {};
        return;
    }
    const auto position = touch_position(event, context);
    auto* container = scrollable_container_at(context, position);
    if (container == nullptr) {
        return;
    }
    sTouchScroll = {
        .fingerId = event.fingerID,
        .tracking = true,
        .scrolling = false,
        .startPosition = position,
        .lastPosition = position,
        .container = container,
        .lastScrollTop = container->GetScrollTop(),
        .lastScrollLeft = container->GetScrollLeft(),
    };
}

void handle_touch_scroll_motion(const SDL_TouchFingerEvent& event, Rml::Context& context) noexcept {
    if (!sTouchScroll.tracking || event.fingerID != sTouchScroll.fingerId) {
        return;
    }
    const auto position = touch_position(event, context);
    const Rml::Vector2f delta = position - sTouchScroll.lastPosition;

    if (!sTouchScroll.scrolling) {
        const float threshold =
            kTouchScrollThreshold * std::max(context.GetDensityIndependentPixelRatio(), 1.0f);
        const Rml::Vector2f total = position - sTouchScroll.startPosition;
        if (total.SquaredMagnitude() < threshold * threshold) {
            sTouchScroll.lastPosition = position;
            return;
        }
        sTouchScroll.scrolling = true;
    }

    auto* container = sTouchScroll.container;
    if (container == nullptr) {
        sTouchScroll = {};
        return;
    }

    const float currentTop = container->GetScrollTop();
    const float currentLeft = container->GetScrollLeft();
    const bool nativeScrolled =
        currentTop != sTouchScroll.lastScrollTop || currentLeft != sTouchScroll.lastScrollLeft;

    if (nativeScrolled) {
        // RmlUi 自带的触摸滚动已生效，跟随即可，避免双重滚动
        sTouchScroll.lastScrollTop = currentTop;
        sTouchScroll.lastScrollLeft = currentLeft;
    } else {
        const float maxTop =
            std::max(0.f, container->GetScrollHeight() - container->GetClientHeight());
        const float maxLeft =
            std::max(0.f, container->GetScrollWidth() - container->GetClientWidth());
        container->SetScrollTop(std::clamp(currentTop - delta.y, 0.f, maxTop));
        container->SetScrollLeft(std::clamp(currentLeft - delta.x, 0.f, maxLeft));
        sTouchScroll.lastScrollTop = container->GetScrollTop();
        sTouchScroll.lastScrollLeft = container->GetScrollLeft();
    }

    sTouchScroll.lastPosition = position;
}

void handle_touch_scroll_end(const SDL_TouchFingerEvent& event) noexcept {
    if (sTouchScroll.tracking && event.fingerID == sTouchScroll.fingerId) {
        sTouchScroll = {};
    }
}

"""

TOUCH_SCROLL_FINGER_SWITCH = """        switch (event.type) {
        case SDL_EVENT_FINGER_DOWN:
            handle_touch_scroll_down(event.tfinger, *context);
            break;
        case SDL_EVENT_FINGER_MOTION:
            handle_touch_scroll_motion(event.tfinger, *context);
            break;
        case SDL_EVENT_FINGER_UP:
        case SDL_EVENT_FINGER_CANCELED:
            handle_touch_scroll_end(event.tfinger);
            break;
        default:
            break;
        }
        if (handle_touch_menu_tap(*context, event)) {"""


def patch_input_touch_scroll() -> None:
    path = ROOT / "src" / "dusk" / "ui" / "input.cpp"
    if not path.exists():
        print("[skip] src/dusk/ui/input.cpp 不存在")
        return
    text = path.read_text(encoding="utf-8")
    if "kTouchScrollThreshold" in text:
        print("[ok] input.cpp 已包含触摸滚动适配")
        return

    anchors = [
        ("kMenuTapMoveThreshold = 12.0f;", """constexpr float kMenuTapMoveThreshold = 12.0f;
constexpr double kMenuTapMaxDownSpan = 0.18;"""),
        ("TouchTapState sTouchMenuTap;", "TouchTapState sTouchMenuTap;\nRml::Vector2f sNavAxis;"),
        ("void emit_key_press(", "void emit_key_press(Rml::Context& context, Rml::Input::KeyIdentifier key) noexcept {"),
        ("reset_input_state", """void reset_input_state() noexcept {
    clear_gamepad_repeats();
    reset_touch_menu_tap();
    sNavAxis = {};"""),
        ("handle_touch_menu_tap", """        event.type == SDL_EVENT_FINGER_UP || event.type == SDL_EVENT_FINGER_CANCELED)
    {
        if (handle_touch_menu_tap(*context, event)) {"""),
    ]
    for name, needle in anchors:
        if needle not in text:
            print("[warn] input.cpp 找不到锚点 %s，跳过触摸滚动适配" % name)
            return

    text = text.replace(
        """constexpr float kMenuTapMoveThreshold = 12.0f;
constexpr double kMenuTapMaxDownSpan = 0.18;""",
        TOUCH_SCROLL_DECL + "constexpr double kMenuTapMaxDownSpan = 0.18;",
        1,
    )
    text = text.replace(
        "TouchTapState sTouchMenuTap;\nRml::Vector2f sNavAxis;",
        TOUCH_SCROLL_STATE + "Rml::Vector2f sNavAxis;",
        1,
    )
    text = text.replace(
        "void emit_key_press(Rml::Context& context, Rml::Input::KeyIdentifier key) noexcept {",
        TOUCH_SCROLL_FUNCS
        + "void emit_key_press(Rml::Context& context, Rml::Input::KeyIdentifier key) noexcept {",
        1,
    )
    text = text.replace(
        """void reset_input_state() noexcept {
    clear_gamepad_repeats();
    reset_touch_menu_tap();
    sNavAxis = {};""",
        """void reset_input_state() noexcept {
    clear_gamepad_repeats();
    reset_touch_menu_tap();
    sTouchScroll = {};
    sNavAxis = {};""",
        1,
    )
    text = text.replace(
        """        event.type == SDL_EVENT_FINGER_UP || event.type == SDL_EVENT_FINGER_CANCELED)
    {
        if (handle_touch_menu_tap(*context, event)) {""",
        """        event.type == SDL_EVENT_FINGER_UP || event.type == SDL_EVENT_FINGER_CANCELED)
    {
"""
        + TOUCH_SCROLL_FINGER_SWITCH,
        1,
    )
    path.write_text(text, encoding="utf-8", newline="\n")
    print("[patched] input.cpp -> 触摸拖动滚动适配")


# —— 适配 5：中文字体 fallback（词典 insert 的双保险） ——
def patch_ui_font() -> None:
    path = ROOT / "src" / "dusk" / "ui" / "ui.cpp"
    if not path.exists():
        print("[skip] src/dusk/ui/ui.cpp 不存在")
        return
    text = path.read_text(encoding="utf-8")
    if "NotoSansCJKsc-Regular.otf" in text:
        print("[ok] ui.cpp 已加载中文字体")
        return
    anchor = '    load_font("NotoMono-Regular.ttf");\n'
    if anchor not in text:
        print("[warn] ui.cpp 找不到字体加载锚点，跳过中文字体适配")
        return
    insert = (
        anchor
        + "    // 中文字体 fallback：界面汉化后，Fira Sans 等字体缺少的汉字由此字体渲染。\n"
        + '    load_font("NotoSansCJKsc-Regular.otf", true);\n'
    )
    path.write_text(text.replace(anchor, insert, 1), encoding="utf-8", newline="\n")
    print("[patched] ui.cpp -> 加载 NotoSansCJKsc-Regular.otf 中文字体")


def main() -> None:
    print("应用汉化版适配补丁：", ROOT)
    patch_app_info()
    patch_gradle()
    patch_window_rcss()
    patch_input_touch_scroll()
    patch_ui_font()


if __name__ == "__main__":
    main()