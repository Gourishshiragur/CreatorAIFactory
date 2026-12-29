"""Professional filmmaking & cinematography language translator for CAIF.

IMPORTANT HONESTY NOTE:
Camera system labels (ARRI Alexa 35, RED V-Raptor, Sony VENICE, anamorphic lenses) are
VISUAL INSTRUCTIONS translated into optical/color/motion effects for AI models and Blender —
CAIF does NOT claim physical access to ARRI, RED, or Sony cinema cameras.
"""

from __future__ import annotations

from typing import Any

HONESTY_DISCLAIMER = (
    "Visual look emulation instructions only — translates cinema optics, color science, and camera "
    "movement into supported prompt/renderer controls. CAIF does not operate physical ARRI/RED/Sony hardware."
)

CAMERA_SYSTEMS: dict[str, dict[str, Any]] = {
    "arri_alexa_35": {
        "label": "ARRI Alexa 35 look",
        "visual_effect": "17-stop organic highlight roll-off, rich natural skin tones, gentle fine filmic grain, deep uncrushed shadows",
        "color_transform": "AgX - Medium High Contrast",
        "grain": 0.14,
    },
    "arri_alexa_mini_lf": {
        "label": "ARRI Alexa Mini LF look",
        "visual_effect": "Large-format shallow depth of field, creamy background falloff, warm organic midtones, subtle halation",
        "color_transform": "AgX - Base Contrast",
        "grain": 0.12,
    },
    "red_v_raptor": {
        "label": "RED V-Raptor look",
        "visual_effect": "Razor-sharp micro-contrast, crisp modern textures, clean deep blacks, vivid high-dynamic-range practicals",
        "color_transform": "AgX - High Contrast",
        "grain": 0.06,
    },
    "sony_venice": {
        "label": "Sony VENICE look",
        "visual_effect": "Clean low-light night sensitivity, natural cyan-blue shadow separation with balanced warm tungsten skin tones",
        "color_transform": "AgX - Punchy",
        "grain": 0.08,
    },
}

LENS_TYPES: dict[str, dict[str, str]] = {
    "anamorphic": {
        "label": "Anamorphic cinematography",
        "visual_effect": "2.39:1 wide cinema framing feel, oval out-of-focus bokeh, gentle horizontal amber/cyan streak flares, subtle barrel distortion",
    },
    "spherical": {
        "label": "Spherical cinema prime",
        "visual_effect": "Geometrically straight lines, clean circular bokeh, crisp edge-to-edge optical clarity, faithful facial proportions",
    },
}

FOCAL_LENGTHS: dict[str, dict[str, Any]] = {
    "18mm": {"mm": 18, "label": "18mm wide-angle", "visual_effect": "Expansive environment scale, dramatic depth exaggeration, looming foreground perspective"},
    "24mm": {"mm": 24, "label": "24mm environmental shot", "visual_effect": "Wide storytelling frame keeping subject connected to architecture, rain, or street context"},
    "35mm": {"mm": 35, "label": "35mm cinematic storytelling", "visual_effect": "Classic narrative balance between expressive character presence and surrounding mood"},
    "50mm": {"mm": 50, "label": "50mm natural perspective", "visual_effect": "True human-eye geometry with zero distortion — ideal for grounded dialogue and truth beats"},
    "85mm": {"mm": 85, "label": "85mm portrait close-up", "visual_effect": "Flattering facial proportions, intimate shallow depth of field isolating eyes, tears, and micro-expressions"},
    "135mm": {"mm": 135, "label": "135mm compression", "visual_effect": "Strong background compression stacking distant lights and fog close behind the character"},
}

CAMERA_MOVEMENTS: dict[str, dict[str, str]] = {
    "dolly_in": {"label": "Dolly-in", "visual_effect": "Smooth slow forward push drawing viewer into the character's emotional revelation or dread"},
    "dolly_out": {"label": "Dolly-out", "visual_effect": "Slow backward pull revealing isolation, vulnerability, or hidden danger in the environment"},
    "tracking_shot": {"label": "Tracking shot", "visual_effect": "Fluid lateral or trailing camera gliding at character pace with believable parallax"},
    "steadicam": {"label": "Steadicam", "visual_effect": "Weightless stabilized floating glide through doorways and corridors in one unbroken take"},
    "handheld": {"label": "Handheld camera", "visual_effect": "Subtle organic breathing micro-motion creating raw documentary intimacy or tension"},
    "crane_shot": {"label": "Crane shot", "visual_effect": "Vertical sweeping rise/descent transitioning from intimate eye-level to grand environment"},
    "drone_establishing": {"label": "Drone establishing shot", "visual_effect": "High sweeping aerial glide orienting geography, weather, and scale"},
    "orbit_shot": {"label": "Orbit shot", "visual_effect": "Measured semicircular arc around the character keeping lighting contrast shifting dynamically"},
    "rack_focus": {"label": "Rack focus", "visual_effect": "Deliberate focus pull shifting sharpness from foreground prop/reflection to character eyes"},
    "over_the_shoulder": {"label": "Over-the-shoulder", "visual_effect": "Foreground blurred shoulder framing the listener for natural two-character dialogue geography"},
    "pov": {"label": "POV", "visual_effect": "First-person eyeline placing the audience directly inside the character's perception"},
    "dutch_angle": {"label": "Dutch angle", "visual_effect": "Subtle 6–12° horizon tilt signaling psychological unease, disorientation, or supernatural threat"},
}

LIGHTING_SETUPS: dict[str, dict[str, str]] = {
    "practical": {"label": "Practical lighting", "visual_effect": "On-screen light sources (bulb, laptop, lamp, train headlight, streetlight) naturally driving illumination"},
    "volumetric": {"label": "Volumetric lighting", "visual_effect": "Visible dusty/misty light beams cutting cleanly through window bars, fog, or doorway cracks"},
    "motivated": {"label": "Motivated lighting", "visual_effect": "Every shadow and key highlight physically traceable to a believable source in the scene"},
    "rim": {"label": "Rim lighting", "visual_effect": "Crisp backlight edging hair, shoulders, and raindrops to separate the subject from dark backgrounds"},
    "chiaroscuro": {"label": "Chiaroscuro", "visual_effect": "Dramatic high-contrast warm-key vs deep shadow modeling sculpting facial planes and tension"},
    "natural_window": {"label": "Natural window lighting", "visual_effect": "Soft directional daylight through sheer curtains with bright catchlights in eyes"},
    "moonlight": {"label": "Moonlight", "visual_effect": "Cool low-key blue-silver ambient fill preserving nocturnal atmosphere without muddy darkness"},
    "atmospheric_fog": {"label": "Atmospheric fog", "visual_effect": "Layered mist creating aerial perspective separation across foreground, midground, and distance"},
    "realistic_reflections": {"label": "Realistic reflections", "visual_effect": "Specular wet pavement, wooden floor sheen, glass windows, and mirror reflections carrying story cues"},
}


def build_cinematography_spec(
    camera_system: str = "arri_alexa_35",
    lens_type: str = "anamorphic",
    focal_length: str = "35mm",
    movement: str = "dolly_in",
    lighting: list[str] | None = None,
    subject_action: str = "",
    environment: str = "",
    audio_note: str = "",
    fps: int = 24,
    lens_breathing: bool = True,
    focus_pulling: bool = False,
) -> dict[str, Any]:
    """Translate professional cinema parameters into structured model controls and a clean prompt block."""
    cam = CAMERA_SYSTEMS.get(camera_system, CAMERA_SYSTEMS["arri_alexa_35"])
    lens = LENS_TYPES.get(lens_type, LENS_TYPES["anamorphic"])
    fl = FOCAL_LENGTHS.get(focal_length, FOCAL_LENGTHS["35mm"])
    mv = CAMERA_MOVEMENTS.get(movement, CAMERA_MOVEMENTS["dolly_in"])
    chosen_lights = [LIGHTING_SETUPS[k] for k in (lighting or ["motivated", "volumetric", "realistic_reflections"]) if k in LIGHTING_SETUPS]
    if not chosen_lights:
        chosen_lights = [LIGHTING_SETUPS["motivated"], LIGHTING_SETUPS["natural_window"]]

    motion_notes = [f"{int(fps)} fps cinematic motion", "natural 180-degree shutter motion blur", "shallow depth of field"]
    if lens_breathing:
        motion_notes.append("subtle organic lens breathing")
    if focus_pulling:
        motion_notes.append("smooth deliberate focus pull onto subject eyes")

    light_text = "; ".join(f"{l['label']} ({l['visual_effect']})" for l in chosen_lights)
    prompt_block = (
        f"Style: Cinematic live-action/film aesthetic ({cam['label']}: {cam['visual_effect']}), "
        f"{lens['label']} ({fl['label']} — {fl['visual_effect']}), {', '.join(motion_notes)}.\n"
        f"Subject & Action: {subject_action or '[Single slow natural expressive action with crisp eye catchlights]'}.\n"
        f"Camera: {mv['label']} — {mv['visual_effect']}. One continuous unbroken take.\n"
        f"Lighting & Environment: {environment + '. ' if environment else ''}{light_text}.\n"
        f"Audio: {audio_note or 'Natural motivated ambient sound only, clean dialogue space'}.\n"
        "Negative: glossy plastic skin, jittery flickering frames, warped faces, rubbery motion, unmotivated flat lighting."
    )
    return {
        "honesty_disclaimer": HONESTY_DISCLAIMER,
        "camera_system": {"id": camera_system if camera_system in CAMERA_SYSTEMS else "arri_alexa_35", **cam},
        "lens_type": {"id": lens_type if lens_type in LENS_TYPES else "anamorphic", **lens},
        "focal_length": {"id": focal_length if focal_length in FOCAL_LENGTHS else "35mm", **fl},
        "movement": {"id": movement if movement in CAMERA_MOVEMENTS else "dolly_in", **mv},
        "lighting": chosen_lights,
        "motion_controls": {"fps": int(fps), "shutter_angle_deg": 180, "lens_breathing": lens_breathing, "focus_pulling": focus_pulling},
        "blender_controls": {"color_transform": cam["color_transform"], "lens_mm": fl["mm"], "fps": int(fps), "film_grain": cam["grain"]},
        "prompt_block": prompt_block,
    }


def list_filmmaking_vocabulary() -> dict[str, Any]:
    return {
        "honesty_disclaimer": HONESTY_DISCLAIMER,
        "camera_systems": CAMERA_SYSTEMS,
        "lens_types": LENS_TYPES,
        "focal_lengths": FOCAL_LENGTHS,
        "camera_movements": CAMERA_MOVEMENTS,
        "lighting_setups": LIGHTING_SETUPS,
    }
