#include <SDL3/SDL.h>

// Window flags are 64-bit macros Swift can't import; these constants can.
static const SDL_WindowFlags CSDL3_WINDOW_RESIZABLE = SDL_WINDOW_RESIZABLE;
static const SDL_WindowFlags CSDL3_WINDOW_HIGH_PIXEL_DENSITY = SDL_WINDOW_HIGH_PIXEL_DENSITY;
