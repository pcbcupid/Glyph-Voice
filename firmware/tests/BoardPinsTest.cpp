#include "../glyph_voice/config.h"

static_assert(Config::MIC_LR == 16 && Config::MIC_WS == 17);
static_assert(Config::MIC_SD == 23 && Config::MIC_SCK == 22);
static_assert(Config::STATUS_LED == 14);
static_assert(Config::RECORD_BUTTON == 9);
static_assert(Config::STATUS_LED != Config::RECORD_BUTTON);
static_assert(Config::STATUS_LED != Config::MIC_LR && Config::STATUS_LED != Config::MIC_WS);
static_assert(Config::STATUS_LED != Config::MIC_SD && Config::STATUS_LED != Config::MIC_SCK);

int main() {}
