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
6. 整合包目录自动识别（`src/dusk/data.*` / `texture_replacements.cpp` /
   `m_Do_main.cpp`）：程序旁或 Android 内部存储的 Dusklight整合包 目录里放 ISO +
   texture_replacements，自动选择镜像、匹配语言并加载高清纹理；同时修复 --dvd
   启动时未按光盘区域切换游戏语言导致日版盘崩溃的问题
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
        border-left-width: 0;
        border-right-width: 0;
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
        border-right-width: 0;
        border-bottom-width: 1dp;
        border-bottom-color: var(--color-border);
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
    normalized = text.replace("border-left: none;", "border-left-width: 0;")
    normalized = normalized.replace("border-right: none;", "border-right-width: 0;")
    normalized = normalized.replace(
        "border-bottom: 1dp var(--color-border);",
        "border-bottom-width: 1dp;\n        border-bottom-color: var(--color-border);",
    )
    if RCSS_MARKER in text:
        if normalized != text:
            path.write_text(normalized, encoding="utf-8", newline="\n")
            print("[patched] window.rcss -> 修正 border-*: none 语法")
        else:
            print("[ok] window.rcss 已包含窄屏适配")
        return

    if normalized != text:
        text = normalized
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


# —— 适配 6：整合包目录自动识别 + --dvd 语言匹配 ——
BUNDLE_DATA_HPP_OLD = """std::string abbreviated_path_string(const std::filesystem::path& path);

}  // namespace dusk::data
"""
BUNDLE_DATA_HPP_NEW = """std::string abbreviated_path_string(const std::filesystem::path& path);

// 汉化版：ISO 与纹理同目录自动识别（校验有效光盘 + 匹配光盘 ID 的纹理）
std::filesystem::path find_bundle_root();
std::filesystem::path find_bundle_disc_image(const std::filesystem::path& bundle);
std::filesystem::path find_bundle_texture_root(const std::filesystem::path& bundle,
    std::string_view gameId = {});

}  // namespace dusk::data
"""

BUNDLE_DATA_CPP_INCLUDES_OLD = "#include <string>\n"
BUNDLE_DATA_CPP_INCLUDES_NEW = """#include <SDL3/SDL_filesystem.h>
#include <algorithm>
#include <cctype>
#include <cstdlib>
#include <string>
#include <string_view>
#include <vector>
"""

BUNDLE_DATA_CPP_CODE = r"""
namespace {

bool is_disc_image_path(const std::filesystem::path& path) {
    // 用 u8string() 而不是 string()：Windows 上 string() 走本地代码页，遇到中文文件名会抛异常
    std::u8string ext = path.extension().u8string();
    for (char8_t& c : ext) {
        if (c >= u8'A' && c <= u8'Z') {
            c = static_cast<char8_t>(c - u8'A' + u8'a');
        }
    }
    return ext == u8".iso" || ext == u8".gcm" || ext == u8".ciso" || ext == u8".gcz" ||
           ext == u8".nfs" || ext == u8".rvz" || ext == u8".wbfs" || ext == u8".wia" ||
           ext == u8".tgc";
}

bool is_replacement_file_path(const std::filesystem::path& path) {
    std::u8string ext = path.extension().u8string();
    for (char8_t& c : ext) {
        if (c >= u8'A' && c <= u8'Z') {
            c = static_cast<char8_t>(c - u8'A' + u8'a');
        }
    }
    if (ext != u8".dds" && ext != u8".png") {
        return false;
    }
    // 只认 Aurora 纹理替换命名 tex1_*，避免把程序目录里普通图标 PNG 当成纹理包
    std::u8string name = path.filename().u8string();
    for (char8_t& c : name) {
        if (c >= u8'A' && c <= u8'Z') {
            c = static_cast<char8_t>(c - u8'A' + u8'a');
        }
    }
    return name.rfind(u8"tex1_", 0) == 0;
}

bool has_replacement_files(const std::filesystem::path& dir, int depth) {
    std::error_code ec;
    std::filesystem::directory_iterator it{
        dir, std::filesystem::directory_options::skip_permission_denied, ec};
    if (ec) {
        return false;
    }
    for (const auto& entry : it) {
        std::error_code typeEc;
        if (entry.is_regular_file(typeEc) && !typeEc) {
            if (is_replacement_file_path(entry.path())) {
                return true;
            }
        } else if (depth > 0 && entry.is_directory(typeEc) && !typeEc) {
            if (has_replacement_files(entry.path(), depth - 1)) {
                return true;
            }
        }
    }
    return false;
}

bool has_direct_replacement_files(const std::filesystem::path& dir) {
    std::error_code ec;
    std::filesystem::directory_iterator it{
        dir, std::filesystem::directory_options::skip_permission_denied, ec};
    if (ec) {
        return false;
    }
    for (const auto& entry : it) {
        std::error_code typeEc;
        if (entry.is_regular_file(typeEc) && !typeEc &&
            is_replacement_file_path(entry.path()))
        {
            return true;
        }
    }
    return false;
}

bool iequals_ascii(std::string_view a, std::string_view b) {
    if (a.size() != b.size()) {
        return false;
    }
    for (size_t i = 0; i < a.size(); ++i) {
        const auto lhs = static_cast<unsigned char>(a[i]);
        const auto rhs = static_cast<unsigned char>(b[i]);
        if (std::tolower(lhs) != std::tolower(rhs)) {
            return false;
        }
    }
    return true;
}

std::string_view game_id_prefix(std::string_view gameId) {
    return gameId.size() >= 3 ? gameId.substr(0, 3) : gameId;
}

// 校验纹理目录确实含有替换文件，且子目录名匹配当前光盘 ID（前 3 位或完整 ID，如 GZ2 / GZ2J01）。
// 防止空的 texture_replacements（程序自动创建）或错配纹理包被当成有效同目录文件。
bool texture_root_matches_game(const std::filesystem::path& root, std::string_view gameId) {
    if (root.empty() || !std::filesystem::is_directory(root)) {
        return false;
    }
    if (has_direct_replacement_files(root)) {
        return true;
    }
    const auto prefix = game_id_prefix(gameId);
    std::error_code ec;
    std::filesystem::directory_iterator it{
        root, std::filesystem::directory_options::skip_permission_denied, ec};
    if (ec) {
        return false;
    }
    for (const auto& entry : it) {
        std::error_code typeEc;
        if (!entry.is_directory(typeEc) || typeEc) {
            continue;
        }
        if (!gameId.empty()) {
            const std::string name = borealis::io::fs_path_to_string(entry.path().filename());
            const bool matches = iequals_ascii(name, gameId) ||
                (!prefix.empty() && iequals_ascii(name, prefix));
            if (!matches) {
                continue;
            }
        }
        if (has_replacement_files(entry.path(), 2)) {
            return true;
        }
    }
    return false;
}

struct DiscCandidate {
    std::filesystem::path path;
    iso::DiscInfo info;
};

std::filesystem::path find_bundle_disc_image_impl(
    const std::filesystem::path& bundle, iso::DiscInfo* outInfo)
{
    if (bundle.empty()) {
        return {};
    }
    std::error_code ec;
    std::filesystem::directory_iterator it{
        bundle, std::filesystem::directory_options::skip_permission_denied, ec};
    if (ec) {
        return {};
    }
    std::vector<DiscCandidate> candidates;
    for (const auto& entry : it) {
        std::error_code typeEc;
        if (!entry.is_regular_file(typeEc) || typeEc) {
            continue;
        }
        if (!is_disc_image_path(entry.path())) {
            continue;
        }
        const std::string pathString = borealis::io::fs_path_to_string(entry.path());
        iso::DiscInfo info{};
        if (iso::inspect(pathString.c_str(), info) != iso::ValidationError::Success) {
            Log.warn("Skipping invalid or unrecognized disc image: {}", pathString);
            continue;
        }
        candidates.push_back({entry.path(), std::move(info)});
    }
    if (candidates.empty()) {
        return {};
    }
    std::sort(candidates.begin(), candidates.end(),
        [](const DiscCandidate& lhs, const DiscCandidate& rhs) { return lhs.path < rhs.path; });
    const auto lower_name = [](const std::filesystem::path& path) {
        std::u8string name = path.filename().u8string();
        for (char8_t& c : name) {
            if (c >= u8'A' && c <= u8'Z') {
                c = static_cast<char8_t>(c - u8'A' + u8'a');
            }
        }
        return name;
    };
    const auto choose = [outInfo](const DiscCandidate& candidate) {
        if (outInfo != nullptr) {
            *outInfo = candidate.info;
        }
        return candidate.path;
    };
    // 防呆优先级：精确 game.iso > 唯一的 game.* > 唯一有效镜像；多个无法确定时不猜，保留手动选择/旧配置。
    for (const auto& candidate : candidates) {
        if (lower_name(candidate.path) == u8"game.iso") {
            return choose(candidate);
        }
    }
    std::vector<const DiscCandidate*> gameNamed;
    for (const auto& candidate : candidates) {
        if (lower_name(candidate.path).rfind(u8"game.", 0) == 0) {
            gameNamed.push_back(&candidate);
        }
    }
    if (gameNamed.size() == 1) {
        return choose(*gameNamed.front());
    }
    if (candidates.size() == 1) {
        return choose(candidates.front());
    }
    Log.warn("Dusklight bundle '{}' contains multiple disc images; skipping ambiguous auto-selection "
             "(rename the desired one to game.iso or choose it manually)",
        borealis::io::fs_path_to_string(bundle));
    return {};
}

}  // namespace

std::filesystem::path find_bundle_disc_image(const std::filesystem::path& bundle) {
    return find_bundle_disc_image_impl(bundle, nullptr);
}

std::filesystem::path find_bundle_texture_root(
    const std::filesystem::path& bundle, std::string_view gameId)
{
    if (bundle.empty()) {
        return {};
    }
    std::error_code ec;
    const auto textures = bundle / "texture_replacements";
    if (std::filesystem::is_directory(textures, ec)) {
        if (texture_root_matches_game(textures, gameId)) {
            return textures;
        }
        Log.warn("Bundle texture directory '{}' has no replacement files matching disc id '{}'",
            borealis::io::fs_path_to_string(textures), std::string(gameId));
        return {};
    }
    std::error_code iterateEc;
    std::filesystem::directory_iterator it{
        bundle, std::filesystem::directory_options::skip_permission_denied, iterateEc};
    if (!iterateEc) {
        const auto prefix = game_id_prefix(gameId);
        for (const auto& entry : it) {
            std::error_code typeEc;
            if (!entry.is_directory(typeEc) || typeEc) {
                continue;
            }
            if (!gameId.empty()) {
                const std::string name = borealis::io::fs_path_to_string(entry.path().filename());
                const bool matches = iequals_ascii(name, gameId) ||
                    (!prefix.empty() && iequals_ascii(name, prefix));
                if (!matches) {
                    continue;
                }
            }
            if (has_replacement_files(entry.path(), 2)) {
                return entry.path();
            }
        }
    }
    if (has_direct_replacement_files(bundle)) {
        return bundle;
    }
    return {};
}

std::filesystem::path find_bundle_root() {
    std::vector<std::filesystem::path> candidates;
    const auto add = [&candidates](const std::filesystem::path& path) {
        if (!path.empty()) {
            candidates.push_back(path);
        }
    };
    if (const char* bundleEnv = std::getenv("DUSK_BUNDLE_DIR");
        bundleEnv != nullptr && bundleEnv[0] != '\0')
    {
        add(borealis::io::fs_path_from_utf8(bundleEnv));
    }
#if defined(__ANDROID__)
    // 优先命名目录；也支持直接放在内部存储根目录 / Download 或应用数据目录
    add(std::filesystem::path("/storage/emulated/0/Dusklight"));
    add(borealis::io::fs_path_from_utf8("/storage/emulated/0/Dusklight整合包"));
    add(std::filesystem::path("/storage/emulated/0/Download/Dusklight"));
    add(std::filesystem::path("/storage/emulated/0/Documents/Dusklight"));
    add(std::filesystem::path("/storage/emulated/0/Android/data/dev.twilitrealm.dusk/files"));
    add(std::filesystem::path("/storage/emulated/0/Download"));
    add(std::filesystem::path("/storage/emulated/0"));
#else
    const auto add_near = [&add](const std::filesystem::path& base) {
        if (base.empty()) {
            return;
        }
        // ISO 与 texture_replacements 直接放在同一目录（程序目录/上一级/AppImage 所在目录）时直接识别
        add(base);
        add(base / borealis::io::fs_path_from_utf8("Dusklight整合包"));
        add(base / "Dusklight");
        add(base / "bundle");
    };
    if (const char* basePath = SDL_GetBasePath(); basePath != nullptr) {
        auto base = borealis::io::fs_path_from_utf8(basePath);
        // SDL_GetBasePath() 可能带结尾分隔符（如 D:\Dusklight\app\）：先去掉空文件名，
        // 否则 base.parent_path() 仍是 app 目录本身，扫描不到上一级目录里的游戏文件。
        while (!base.has_filename() && base.has_parent_path() && base != base.root_path()) {
            base = base.parent_path();
        }
        add_near(base);
        if (base.has_parent_path() && base.parent_path() != base) {
            add_near(base.parent_path());
        }
    }
    if (const char* appImage = std::getenv("APPIMAGE");
        appImage != nullptr && appImage[0] != '\0')
    {
        add_near(borealis::io::fs_path_from_utf8(appImage).parent_path());
    }
#endif
    std::filesystem::path partialCandidate;
    for (const auto& candidate : candidates) {
        std::error_code ec;
        if (!std::filesystem::is_directory(candidate, ec)) {
            continue;
        }
        iso::DiscInfo discInfo{};
        const auto disc = find_bundle_disc_image_impl(candidate, &discInfo);
        if (!disc.empty()) {
            const auto texture = find_bundle_texture_root(candidate, discInfo.gameId);
            if (!texture.empty()) {
                // 优先返回：有效光盘镜像 + 匹配该光盘 ID 的纹理，成对完整才算首选
                return candidate;
            }
        }
        if (partialCandidate.empty()) {
            if (!disc.empty() || !find_bundle_texture_root(candidate, {}).empty()) {
                // 只有单项时先记录，继续找完整目录；找不到完整目录再用它做局部兜底
                partialCandidate = candidate;
            }
        }
    }
    return partialCandidate;
}

}  // namespace dusk::data

"""

BUNDLE_MAIN_HELPER = """static void select_disc_language_if_needed(const dusk::iso::DiscInfo& discInfo) {
    const auto languages = dusk::language::available_languages(discInfo);
    if (languages.empty()) {
        return;
    }
    auto& language = dusk::getSettings().game.language;
    const auto current = language.getValue();
    if (std::ranges::find(languages, current) == languages.end()) {
        language.setValue(languages.front());
        DuskLog.info("Disc language fallback: {} -> {}", static_cast<int>(current),
            static_cast<int>(languages.front()));
    }
}

"""

BUNDLE_MAIN_BLOCK = """
    // 汉化版：整合包目录自动识别（Windows / Linux / Android 通用）
    if (const auto bundleRoot = dusk::data::find_bundle_root(); !bundleRoot.empty()) {
        DuskLog.info("Found Dusklight bundle directory: {}",
            borealis::io::fs_path_to_string(bundleRoot));
        const auto bundleDisc = dusk::data::find_bundle_disc_image(bundleRoot);
        if (!bundleDisc.empty()) {
            const std::string savedDisc = dusk::getSettings().backend.isoPath.getValue();
            std::error_code savedEc;
            const bool savedUsable = !savedDisc.empty() &&
                std::filesystem::exists(borealis::io::fs_path_from_utf8(savedDisc), savedEc);
            if (!savedUsable) {
                const auto bundleDiscString = borealis::io::fs_path_to_string(bundleDisc);
                dusk::getSettings().backend.isoPath.setValue(bundleDiscString);
                dusk::getSettings().backend.isoVerification.setValue(
                    dusk::DiscVerificationState::Unknown);
                dusk::iso::DiscInfo bundleInfo{};
                if (dusk::iso::inspect(bundleDiscString.c_str(), bundleInfo) ==
                    dusk::iso::ValidationError::Success)
                {
                    select_disc_language_if_needed(bundleInfo);
                }
                dusk::config::save();
                DuskLog.info("Bundle: automatically using disc image {}", bundleDiscString);
            }
        }
    }
"""

BUNDLE_TEX_ROOT_OLD = """    const auto root = ConfigPath / "texture_replacements";
    s_directoryGroup = aurora::texture::load_replacement_directory(
        root, {.priority = kUserTextureReplacementPriority});
"""
BUNDLE_TEX_ROOT_NEW = """    auto root = ConfigPath / "texture_replacements";
    if (const auto bundleRoot = dusk::data::find_bundle_root(); !bundleRoot.empty()) {
        std::string gameId;
        const std::string configuredDisc = getSettings().backend.isoPath.getValue();
        if (!configuredDisc.empty()) {
            dusk::iso::DiscInfo info{};
            if (dusk::iso::inspect(configuredDisc.c_str(), info) == dusk::iso::ValidationError::Success) {
                gameId = info.gameId;
            }
        }
        const auto bundleTextures = dusk::data::find_bundle_texture_root(bundleRoot, gameId);
        if (!bundleTextures.empty()) {
            root = bundleTextures;
            DuskLog.info("使用同目录纹理文件夹：{}", borealis::io::fs_path_to_string(root));
        }
    }
    s_directoryGroup = aurora::texture::load_replacement_directory(
        root, {.priority = kUserTextureReplacementPriority});
"""

BUNDLE_DVD_OLD = """                dusk::getSettings().backend.isoPath.setValue(dvdLocation);
                dusk::getSettings().backend.isoVerification.setValue(
                    dusk::DiscVerificationState::Unknown);
                dusk::config::save();
"""
BUNDLE_DVD_NEW = """                dusk::getSettings().backend.isoPath.setValue(dvdLocation);
                dusk::getSettings().backend.isoVerification.setValue(
                    dusk::DiscVerificationState::Unknown);
                select_disc_language_if_needed(discInfo);
                dusk::config::save();
"""


def patch_bundle_auto_detect() -> None:
    data_hpp = ROOT / "src" / "dusk" / "data.hpp"
    data_cpp = ROOT / "src" / "dusk" / "data.cpp"
    tex_cpp = ROOT / "src" / "dusk" / "texture_replacements.cpp"
    main_cpp = ROOT / "src" / "m_Do" / "m_Do_main.cpp"
    if not all(p.exists() for p in (data_hpp, data_cpp, tex_cpp, main_cpp)):
        print("[skip] 整合包自动识别：源码文件不完整")
        return
    hpp = data_hpp.read_text(encoding="utf-8")
    if "find_bundle_root" in hpp:
        print("[ok] 整合包目录自动识别适配已存在")
        return
    if BUNDLE_DATA_HPP_OLD not in hpp:
        print("[warn] data.hpp 锚点缺失，跳过整合包适配")
        return
    if "#include <string_view>" not in hpp:
        hpp = hpp.replace("#include <string>\n", "#include <string>\n#include <string_view>\n", 1)
    data_hpp.write_text(hpp.replace(BUNDLE_DATA_HPP_OLD, BUNDLE_DATA_HPP_NEW, 1), encoding="utf-8", newline="\n")

    d = data_cpp.read_text(encoding="utf-8")
    if BUNDLE_DATA_CPP_INCLUDES_OLD not in d or d.count("}  // namespace dusk::data\n") != 1:
        print("[warn] data.cpp 锚点缺失，跳过整合包适配")
        return
    if '#include "dusk/iso_validate.hpp"' not in d:
        d = d.replace('#include "dusk/app_info.hpp"\n', '#include "dusk/app_info.hpp"\n#include "dusk/iso_validate.hpp"\n', 1)
    d = d.replace(BUNDLE_DATA_CPP_INCLUDES_OLD, BUNDLE_DATA_CPP_INCLUDES_NEW, 1)
    d = d.replace("}  // namespace dusk::data\n", BUNDLE_DATA_CPP_CODE, 1)
    data_cpp.write_text(d, encoding="utf-8", newline="\n")

    tx = tex_cpp.read_text(encoding="utf-8")
    tx = tx.replace('#include "dusk/logging.h"\n', '#include "dusk/data.hpp"\n#include "dusk/iso_validate.hpp"\n#include "dusk/logging.h"\n', 1)
    tx = tx.replace("#include <aurora/texture.hpp>\n", "#include <aurora/texture.hpp>\n#include <borealis/io.hpp>\n", 1)
    if BUNDLE_TEX_ROOT_OLD in tx:
        tx = tx.replace(BUNDLE_TEX_ROOT_OLD, BUNDLE_TEX_ROOT_NEW, 1)
    tex_cpp.write_text(tx, encoding="utf-8", newline="\n")

    m = main_cpp.read_text(encoding="utf-8")
    m = m.replace('#include "dusk/data.hpp"\n', '#include "dusk/data.hpp"\n#include "dusk/language.hpp"\n', 1)
    m = m.replace('#include <filesystem>\n', '#include <algorithm>\n#include <filesystem>\n', 1)
    entry = "// =========================================================================\n// PC ENTRY POINT\n// =========================================================================\n"
    m = m.replace(entry, entry + BUNDLE_MAIN_HELPER, 1)
    load = '    dusk::config::load_from_user_preferences();\n    ApplyCVarOverrides(parsed_arg_options["cvar"]);\n'
    m = m.replace(load, load + BUNDLE_MAIN_BLOCK, 1)
    if BUNDLE_DVD_OLD in m:
        m = m.replace(BUNDLE_DVD_OLD, BUNDLE_DVD_NEW, 1)
    main_cpp.write_text(m, encoding="utf-8", newline="\n")
    print("[patched] 整合包目录自动识别（data.* / texture_replacements.cpp / m_Do_main.cpp）")


# —— 适配 7：Android 11+ 独立权限引导 Activity（授权后再启动 DuskActivity，避免 recreate 杀死 SDL 原生进程）——
ANDROID_PERMISSION_ACTIVITY_JAVA = """package dev.twilitrealm.dusk;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.Settings;

public class DuskPermissionActivity extends Activity {
    private static final int REQUEST_ALL_FILES = 4453;
    private boolean waiting = false;
    private boolean pausedForSettings = false;
    private boolean launched = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R || Environment.isExternalStorageManager()) {
            launchMain();
            return;
        }
        waiting = true;
        try {
            Intent intent = new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                    Uri.parse("package:" + getPackageName()));
            startActivityForResult(intent, REQUEST_ALL_FILES);
        } catch (Exception e) {
            try {
                startActivityForResult(new Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION),
                        REQUEST_ALL_FILES);
            } catch (Exception ignored) {
                waiting = false;
                launchMain();
            }
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (waiting && !launched) {
            pausedForSettings = true;
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (pausedForSettings && !launched) {
            pausedForSettings = false;
            waiting = false;
            launchMain();
        } else if (waiting && !launched && Environment.isExternalStorageManager()) {
            waiting = false;
            launchMain();
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQUEST_ALL_FILES) {
            waiting = false;
            launchMain();
        }
    }

    private void launchMain() {
        if (launched) {
            return;
        }
        launched = true;
        Intent intent = new Intent(this, DuskActivity.class);
        Intent source = getIntent();
        if (source != null) {
            Bundle extras = source.getExtras();
            if (extras != null) {
                intent.putExtras(extras);
            }
            if (source.getData() != null) {
                intent.setData(source.getData());
            }
        }
        intent.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        startActivity(intent);
        finish();
    }
}
"""

ANDROID_PERM_IMPORTS_OLD = """import android.content.Intent;
import android.os.Bundle;
import android.util.Log;
"""
ANDROID_PERM_IMPORTS_NEW = """import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.Settings;
import android.util.Log;
"""
ANDROID_PERM_CLASS_OLD = """public class DuskActivity extends BorealisActivity {
    private static final String TAG = "DuskActivity";
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        extractBundledMods();
        super.onCreate(savedInstanceState);
    }
"""
ANDROID_PERM_CLASS_OLD_WITH_PROMPT = """public class DuskActivity extends BorealisActivity {
    private static final String TAG = "DuskActivity";
    private boolean askedAllFilesPermission = false;
    private boolean waitingForAllFilesPermission = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        extractBundledMods();
        super.onCreate(savedInstanceState);
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
            return;
        }
        if (Environment.isExternalStorageManager()) {
            if (waitingForAllFilesPermission) {
                waitingForAllFilesPermission = false;
                // 授权在原生启动扫描之后才拿到：重建 Activity 让 native 重新扫描同目录文件
                recreate();
            }
            return;
        }
        if (!askedAllFilesPermission) {
            askedAllFilesPermission = true;
            waitingForAllFilesPermission = true;
            try {
                Intent intent = new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                        Uri.parse("package:" + getPackageName()));
                startActivity(intent);
            } catch (Exception e) {
                try {
                    startActivity(new Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION));
                } catch (Exception ignored) {
                    waitingForAllFilesPermission = false;
                }
            }
        } else if (waitingForAllFilesPermission) {
            // 用户返回但未授权：不循环弹窗，保留预启动界面手动选盘兜底
            waitingForAllFilesPermission = false;
        }
    }
"""

ANDROID_MANIFEST_OLD = """            android:launchMode="singleInstance"
            android:preferMinimalPostProcessing="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
            <intent-filter>
                <action android:name="android.hardware.usb.action.USB_DEVICE_ATTACHED" />
            </intent-filter>
        </activity>
"""
ANDROID_MANIFEST_NEW = """            android:launchMode="singleInstance"
            android:preferMinimalPostProcessing="true">
            <intent-filter>
                <action android:name="android.hardware.usb.action.USB_DEVICE_ATTACHED" />
            </intent-filter>
        </activity>

        <activity
            android:name="dev.twilitrealm.dusk.DuskPermissionActivity"
            android:exported="true"
            android:label="@string/app_name"
            android:theme="@android:style/Theme.Translucent.NoTitleBar"
            android:launchMode="singleTask">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
"""


def patch_android_all_files_permission() -> None:
    activity = ROOT / "platforms" / "android" / "app" / "src" / "main" / "java" / "com" / "twilitrealm" / "dusk" / "DuskActivity.java"
    perm_activity = activity.with_name("DuskPermissionActivity.java")
    manifest = ROOT / "platforms" / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    if not activity.exists():
        print("[skip] Android 权限引导：DuskActivity.java 不存在")
        return
    text = activity.read_text(encoding="utf-8")
    if ANDROID_PERM_CLASS_OLD_WITH_PROMPT in text:
        # 回退上一版在 DuskActivity.onCreate/onResume 里做 recreate 的方案（recreate 会结束 SDL 原生进程）
        text = text.replace(ANDROID_PERM_IMPORTS_NEW, ANDROID_PERM_IMPORTS_OLD, 1)
        text = text.replace(ANDROID_PERM_CLASS_OLD_WITH_PROMPT, ANDROID_PERM_CLASS_OLD, 1)
        activity.write_text(text, encoding="utf-8", newline="\n")
    perm_activity.write_text(ANDROID_PERMISSION_ACTIVITY_JAVA, encoding="utf-8", newline="\n")
    if manifest.exists():
        m = manifest.read_text(encoding="utf-8")
        if ANDROID_MANIFEST_OLD in m:
            m = m.replace(ANDROID_MANIFEST_OLD, ANDROID_MANIFEST_NEW, 1)
            manifest.write_text(m, encoding="utf-8", newline="\n")
            print("[patched] Android 11+ 独立权限引导 Activity（DuskPermissionActivity）")
        elif "DuskPermissionActivity" in m:
            print("[ok] Android 独立权限引导已存在")
        else:
            print("[warn] AndroidManifest.xml 锚点缺失，跳过权限引导")
    else:
        print("[warn] AndroidManifest.xml 不存在，跳过权限引导")

def main() -> None:
    print("应用汉化版适配补丁：", ROOT)
    patch_app_info()
    patch_gradle()
    patch_window_rcss()
    patch_input_touch_scroll()
    patch_ui_font()
    patch_bundle_auto_detect()
    patch_android_all_files_permission()


if __name__ == "__main__":
    main()