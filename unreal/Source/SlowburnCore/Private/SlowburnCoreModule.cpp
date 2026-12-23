// Unreal wants every module to register itself. Outside Unreal there is nothing to register.
#if defined(UE_MODULE_NAME) || defined(UE_BUILD_DEBUG) || defined(UE_BUILD_DEVELOPMENT) || defined(UE_BUILD_SHIPPING) || defined(UE_BUILD_TEST)
#include "Modules/ModuleManager.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, SlowburnCore)
#endif
