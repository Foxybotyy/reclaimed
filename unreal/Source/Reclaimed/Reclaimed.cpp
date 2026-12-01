// The game is Blueprint-driven; this module exists so the project builds its own game target (needed for the
// motion-matching and traversal plugins from the Game Animation Sample, which the prebuilt UnrealGame lacks).
#include "Reclaimed.h"
#include "Modules/ModuleManager.h"

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, Reclaimed, "Reclaimed");
