#include <SDL.h>
#include <assert.h>
#include <stdio.h>
#include "SDL_mfiaxis.h"

static void set_mapping(const char *guid, int reversed)
{
    char mapping[512];
    snprintf(mapping, sizeof(mapping), "%s,Virtual iOS controller,leftx:a0,lefty:a1%s,a:b0,b:b1,dpup:b2,dpdown:b3,", guid, reversed ? "~" : "");
    assert(SDL_GameControllerAddMapping(mapping) >= 0);
}

int main(void)
{
    assert(SDL_Init(SDL_INIT_GAMECONTROLLER) == 0);
    int device = SDL_JoystickAttachVirtual(SDL_JOYSTICK_TYPE_GAMECONTROLLER, 2, 4, 0);
    assert(device >= 0);
    SDL_Joystick *joystick = SDL_JoystickOpen(device);
    assert(joystick);
    char guid[33];
    SDL_JoystickGetGUIDString(SDL_JoystickGetGUID(joystick), guid, sizeof(guid));
    set_mapping(guid, 1);
    SDL_GameController *controller = SDL_GameControllerOpen(device);
    assert(controller);
    /* Reproduce the bug: raw iOS up is positive; SDL's mapped Y is negative. */
    assert(SDL_JoystickSetVirtualAxis(joystick, 1, 32767) == 0);
    SDL_JoystickUpdate();
    assert(SDL_JoystickGetAxis(joystick, 1) > 8192);
    assert(SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_LEFTY) < -8192);
    SDL_GameControllerClose(controller);
    set_mapping(guid, 0);
    controller = SDL_GameControllerOpen(device);
    assert(controller);
    /* Correcting the raw sample and the mapping keeps SDL's logical value. */
    assert(SDL_JoystickSetVirtualAxis(joystick, 1, SDL_MFIPhysicalAxisValue("Left Thumbstick Y Axis", 1.0f)) == 0);
    SDL_JoystickUpdate();
    assert(SDL_JoystickGetAxis(joystick, 1) < -8192);
    assert(SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_LEFTY) < -8192);
    assert(SDL_JoystickSetVirtualAxis(joystick, 1, SDL_MFIPhysicalAxisValue("Left Thumbstick Y Axis", -1.0f)) == 0);
    SDL_JoystickUpdate();
    assert(SDL_JoystickGetAxis(joystick, 1) > 8192);
    assert(SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_LEFTY) > 8192);
    assert(SDL_JoystickSetVirtualAxis(joystick, 0, SDL_MFIPhysicalAxisValue("Left Thumbstick X Axis", 1.0f)) == 0);
    assert(SDL_JoystickSetVirtualButton(joystick, 2, 1) == 0);
    SDL_JoystickUpdate();
    assert(SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_LEFTX) > 8192);
    assert(SDL_GameControllerGetButton(controller, SDL_CONTROLLER_BUTTON_DPAD_UP));
    SDL_GameControllerClose(controller);
    SDL_JoystickClose(joystick);
    assert(SDL_JoystickDetachVirtual(device) == 0);
    SDL_Quit();
    puts("SDL virtual controller: raw and mapped axes and D-pad passed");
}
