#include "face_ui.h"
#include <stdio.h>

int main(void) {
    FaceUI state;
    face_ui_reset(&state);
    for (int preset = 1; preset <= 7; ++preset) {
        if (!face_ui_press(&state, 0.625, 0.84) || state.preset != preset) return 1;
    }
    if (face_ui_direct_activations(&state) == NULL) return 2;
    for (int index = 0; index < FACE_ACTUATORS; ++index)
        printf("%.17g\n", face_ui_direct_activations(&state)[index]);
    if (!face_ui_press(&state, 0.875, 0.76) || face_ui_direct_activations(&state)) return 3;
    if (state.controls[0] <= 0) return 4;
    face_ui_reset(&state);
    if (face_ui_direct_activations(&state) || state.controls[0] != 0) return 5;
    return 0;
}
