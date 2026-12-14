#include <assert.h>
#include "SDL_mfiaxis.h"

int main(void)
{
    /* Apple GameController reports up as positive, while SDL uses negative. */
    assert(SDL_MFIPhysicalAxisValue("Left Thumbstick Y Axis", 1.0f) == -32767);
    assert(SDL_MFIPhysicalAxisValue("Left Thumbstick Y Axis", -1.0f) == 32767);
    assert(SDL_MFIPhysicalAxisValue("Left Thumbstick Y Axis", 0.0f) == 0);
    assert(SDL_MFIPhysicalAxisValue("Direction Pad Y Axis", 0.5f) < -8192);
    assert(SDL_MFIPhysicalAxisValue("Direction Pad Y Axis", -0.5f) > 8192);
    /* Other axes retain the values expected by their existing SDL mappings. */
    assert(SDL_MFIPhysicalAxisValue("Left Thumbstick X Axis", 1.0f) == 32767);
    assert(SDL_MFIPhysicalAxisValue("Right Thumbstick Y Axis", 1.0f) == 32767);
    assert(SDL_MFIPhysicalAxisValue("Left Trigger", 1.0f) == 32767);
    assert(SDL_MFIPhysicalAxisValue(NULL, -1.0f) == -32767);
    return 0;
}
