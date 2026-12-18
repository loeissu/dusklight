#include "dusk/texture_replacements.hpp"

#include <aurora/texture.hpp>
#include <borealis/io.hpp>

#include "dusk/data.hpp"
#include "dusk/iso_validate.hpp"
#include "dusk/logging.h"
#include "dusk/main.h"
#include "dusk/settings.h"

namespace dusk::texture_replacements {
namespace {
aurora::texture::ReplacementGroup s_directoryGroup;
}

void reload() {
    aurora::texture::unregister_replacements(s_directoryGroup);
    s_directoryGroup.registrations.clear();

    if (!getSettings().game.enableTextureReplacements) {
        return;
    }

    auto root = ConfigPath / "texture_replacements";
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
    DuskLog.info("Texture replacement directory loaded: {} registration(s)",
                 s_directoryGroup.registrations.size());
}

void shutdown() {
    aurora::texture::unregister_replacements(s_directoryGroup);
    s_directoryGroup.registrations.clear();
}

}
