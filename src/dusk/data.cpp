#include "data.hpp"

#include "dusk/app_info.hpp"

#include <borealis/io.hpp>
#include <borealis/log.hpp>

#include <SDL3/SDL_filesystem.h>
#include <algorithm>
#include <cctype>
#include <cstdlib>
#include <string>
#include <vector>

namespace dusk::data {
namespace {

constexpr borealis::Log Log{"dusk::data"};

std::string status_message(const borealis::data::Status& status) {
    using enum borealis::data::ErrorCode;

    std::string message;
    switch (status.code) {
    case None:
        return {};
    case NotInitialized:
        message = "Data folders have not been initialized.";
        break;
    case PreferencePathUnavailable:
        message = "The system data folder is unavailable.";
        break;
    case EmptyPath:
        message = "Choose a folder.";
        break;
    case CreateDirectoryFailed:
        message = "The selected folder could not be created.";
        break;
    case NotDirectory:
        message = "The selected path is not a folder.";
        break;
    case WriteProbeFailed:
        message = "The selected folder is not writable.";
        break;
    case WriteProbeCleanupFailed:
        message = "The selected folder could not be validated.";
        break;
    case DescriptorWriteFailed:
        message = "Dusklight could not save the data folder setting.";
        break;
    case MigrationIncomplete:
        message = "Data migration could not be completed.";
        break;
    case OverrideActive:
        message = "The data folder is fixed by --user-dir for this session.";
        break;
    case Unsupported:
        message = "Changing the data folder is not supported on this platform.";
        break;
    case OpenFolderFailed:
        message = "The data folder could not be opened.";
        break;
    }

    if (!status.path.empty()) {
        message += " (" + borealis::io::fs_path_to_string(status.path) + ")";
    }
    if (status.systemError) {
        message += ": " + status.systemError.message();
    }
    return message;
}

bool operation_succeeded(const borealis::data::Status& status, std::string* errorOut = nullptr) {
    if (status) {
        return true;
    }
    const auto message = status_message(status);
    if (errorOut != nullptr) {
        *errorOut = message;
    }
    Log.warn("{}", message);
    return false;
}

}  // namespace

borealis::data::Manager& manager() {
    static borealis::data::Manager instance{
        AppInfo,
        {
            .defaultPath = {.useDocumentsOnIOS = true},
            .portableRelativePath = "data",
            .legacyApps =
                {
                    {.orgName = "TwilitRealm", .appName = "Dusk"},
                },
            .migration =
                {
                    .directories =
                        {
                            "texture_replacements",
                            "USA",
                            "EUR",
                            "JAP",
                            "MemoryCardA.USA.raw.mods",
                            "MemoryCardA.EUR.raw.mods",
                            "MemoryCardA.JAP.raw.mods",
                            "MemoryCardB.USA.raw.mods",
                            "MemoryCardB.EUR.raw.mods",
                            "MemoryCardB.JAP.raw.mods",
                        },
                    .files =
                        {
                            "achievements.json",
                            "config.json",
                            "controller_ports.dat",
                            "gamecontrollerdb.txt",
                            "imgui.ini",
                            "keyboard_bindings.dat",
                            "states.json",
                        },
                    .extensions = {".controller", ".gci"},
                    .filenamePatterns =
                        {
                            {.prefix = "MemoryCard", .suffix = ".raw"},
                        },
                },
        },
    };
    return instance;
}

Paths initialize_data(const std::filesystem::path& userDirectoryOverride) {
    const auto status = manager().initialize(userDirectoryOverride);
    if (!status && status.code != borealis::data::ErrorCode::MigrationIncomplete) {
        Log.fatal("Failed to initialize data folders: {}", status_message(status));
    }
    if (!status) {
        Log.warn("{} Migration will be retried on the next launch.", status_message(status));
    }
    return manager().paths();
}

std::filesystem::path base_path_relative(const std::filesystem::path& path) {
    return manager().base_path_relative(path);
}

std::filesystem::path configured_data_path() {
    return manager().configured_data_path();
}

std::filesystem::path cache_path() {
    return manager().paths().cachePath;
}

bool open_data_path() {
    return operation_succeeded(manager().open_active_data_path());
}

bool set_custom_data_path(const std::filesystem::path& path, std::string* errorOut) {
    return operation_succeeded(manager().set_custom_data_path(path), errorOut);
}

bool set_custom_data_path(const char* path, std::string* errorOut) {
    if (path == nullptr) {
        if (errorOut != nullptr) {
            *errorOut = "Choose a folder.";
        }
        return false;
    }
    return set_custom_data_path(borealis::io::fs_path_from_utf8(path), errorOut);
}

bool set_portable_data_path() {
    return operation_succeeded(manager().set_portable_data_path());
}

bool reset_data_path() {
    return operation_succeeded(manager().reset_data_path());
}

bool is_default_data_path() {
    return manager().is_default_data_path();
}

bool is_data_path_restart_pending() {
    return manager().is_data_path_restart_pending();
}

std::filesystem::path user_home_path() {
    return manager().user_home_path();
}

std::filesystem::path normalized_display_path(const std::filesystem::path& path) {
    return manager().normalized_display_path(path);
}

std::string abbreviated_path_string(const std::filesystem::path& path) {
    return manager().abbreviated_path_string(path);
}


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

}  // namespace

std::filesystem::path find_bundle_disc_image(const std::filesystem::path& bundle) {
    if (bundle.empty()) {
        return {};
    }
    std::error_code ec;
    std::filesystem::directory_iterator it{
        bundle, std::filesystem::directory_options::skip_permission_denied, ec};
    if (ec) {
        return {};
    }
    std::vector<std::filesystem::path> candidates;
    for (const auto& entry : it) {
        std::error_code typeEc;
        if (!entry.is_regular_file(typeEc) || typeEc) {
            continue;
        }
        if (is_disc_image_path(entry.path())) {
            candidates.push_back(entry.path());
        }
    }
    if (candidates.empty()) {
        return {};
    }
    std::sort(candidates.begin(), candidates.end());
    const auto lower_name = [](const std::filesystem::path& path) {
        std::u8string name = path.filename().u8string();
        for (char8_t& c : name) {
            if (c >= u8'A' && c <= u8'Z') {
                c = static_cast<char8_t>(c - u8'A' + u8'a');
            }
        }
        return name;
    };
    // 防呆优先级：精确 game.iso > 唯一的 game.* > 唯一镜像；多个无法确定时放弃自动选择，保留手动选择/旧配置。
    for (const auto& candidate : candidates) {
        if (lower_name(candidate) == u8"game.iso") {
            return candidate;
        }
    }
    std::vector<std::filesystem::path> gameNamed;
    for (const auto& candidate : candidates) {
        if (lower_name(candidate).rfind(u8"game.", 0) == 0) {
            gameNamed.push_back(candidate);
        }
    }
    if (gameNamed.size() == 1) {
        return gameNamed.front();
    }
    if (candidates.size() == 1) {
        return candidates.front();
    }
    Log.warn("Dusklight bundle '{}' contains multiple disc images; skipping ambiguous auto-selection "
             "(rename the desired one to game.iso or choose it manually)",
        borealis::io::fs_path_to_string(bundle));
    return {};
}

std::filesystem::path find_bundle_texture_root(const std::filesystem::path& bundle) {
    if (bundle.empty()) {
        return {};
    }
    std::error_code ec;
    const auto textures = bundle / "texture_replacements";
    if (std::filesystem::is_directory(textures, ec)) {
        return textures;
    }
    ec.clear();
    std::filesystem::directory_iterator it{
        bundle, std::filesystem::directory_options::skip_permission_denied, ec};
    if (ec) {
        return {};
    }
    for (const auto& entry : it) {
        std::error_code typeEc;
        if (!entry.is_directory(typeEc) || typeEc) {
            continue;
        }
        if (entry.path().filename() == std::filesystem::path("GZ2")) {
            return bundle;
        }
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
        const bool hasDisc = !find_bundle_disc_image(candidate).empty();
        const bool hasTexture = !find_bundle_texture_root(candidate).empty();
        if (hasDisc && hasTexture) {
            // 优先返回同时含有镜像和纹理的完整同放目录，防止靠前的“只有半套文件”的目录抢先命中
            return candidate;
        }
        if (partialCandidate.empty() && (hasDisc || hasTexture)) {
            // 只有单项时先记录，继续找完整目录；找不到完整目录再用它做局部兜底
            partialCandidate = candidate;
        }
    }
    return partialCandidate;
}

}  // namespace dusk::data
