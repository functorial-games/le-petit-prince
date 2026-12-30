#ifndef PILOT_FACE_UI_H
#define PILOT_FACE_UI_H
#include "face_core.h"
typedef struct {
    double controls[FACE_CONTROLS];
    double yaw,pitch;
    int selected,bilateral,preset,view_mode;
} FaceUI;
void face_ui_reset(FaceUI *state);
const double *face_ui_direct_activations(const FaceUI *state);
/* Normalized screen coordinates; rows match native renderer layout. */
bool face_ui_press(FaceUI *state,double x,double y);
void face_ui_drag(FaceUI *state,double x,double y);
#endif
