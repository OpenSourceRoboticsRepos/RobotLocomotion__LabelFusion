// Lets CUDA share OpenGL textures under VirtualGL's EGL back end.
//
// CUDA looks for the current OpenGL context first through GLX and then through EGL. VirtualGL
// answers the GLX question with its own emulated context, which the driver does not know, and
// cudaGraphicsGLRegisterImage fails with "unknown error". The real context is an EGL one. This
// library, loaded with LD_PRELOAD, hides libGL from libcuda only, so that CUDA asks EGL.
#include <dlfcn.h>

#include <cstring>

extern "C" void *dlopen(const char *file, int mode) {
  typedef void *(*Function)(const char *, int);
  static Function original = reinterpret_cast<Function>(dlsym(RTLD_NEXT, "dlopen"));
  Dl_info caller;
  if (file && std::strncmp(file, "libGL.so", 8) == 0 &&
      dladdr(__builtin_return_address(0), &caller) && caller.dli_fname &&
      std::strstr(caller.dli_fname, "libcuda")) {
    return 0;
  }
  return original(file, mode);
}
