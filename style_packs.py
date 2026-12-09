"""Style packs for the image Generator (Nano Banana): a ready-made look added to the prompt, plus your own saved looks (SETTINGS 'style_packs')."""
PACKS = {
    "Photoreal exterior, golden hour": "Photorealistic architectural exterior photograph, warm golden hour light, soft long shadows, clear sky, true materials and colours, 24 mm lens, level verticals.",
    "Twilight exterior": "Photorealistic architectural twilight photograph, deep blue sky, warm lit interiors glowing through the glazing, calm and elegant.",
    "Bright interior": "Photorealistic interior photograph, soft natural daylight through large windows, balanced exposure, true materials, wide lens with straight verticals.",
    "Clean white model": "Architectural massing model render, matte white clay material, soft ambient occlusion, neutral grey background, no textures.",
    "Line drawing": "Architectural ink line drawing, clean confident linework on white paper, light hatching for shadow, no colour.",
    "Watercolour sketch": "Architectural watercolour sketch, loose washes, visible pencil underdrawing, warm paper texture.",
    "Character sheet": "Character sheet of the person in the reference photo(s): front, three-quarter, side and back views, plus face close-ups, full body in neutral pose, even light, plain light-grey background, identical haircut, scars, jewellery, clothing and props in every view, labelled panels.",
    "Location sheet": "Location sheet of this place: wide establishing view, two angles, close detail panels of materials and key props, consistent time of day and light, labelled panels on a plain background.",
    "Product sheet": "Product sheet of this product: front, back, side and three-quarter views, close-ups of the label and material, true colours, soft studio light, plain white background, labelled panels.",
    "Translate text to Afrikaans": "Translate all text in the picture into Afrikaans. Keep the same font, colour, size, placement, lighting and perspective; change nothing else.",
    "Translate text to English": "Translate all text in the picture into English. Keep the same font, colour, size, placement, lighting and perspective; change nothing else.",
    "Translate text to German": "Translate all text in the picture into German. Keep the same font, colour, size, placement, lighting and perspective; change nothing else.",
    "Translate text to French": "Translate all text in the picture into French. Keep the same font, colour, size, placement, lighting and perspective; change nothing else.",
    "Magazine editorial": "High-end architecture magazine photograph, considered composition, soft contrast, natural colour grade, subtle atmosphere.",
}
SAVE = "Save the prompt as a style..."


def names(settings):
    return list(PACKS) + list((settings.get("style_packs") or {}))


def text(name, settings):
    return PACKS.get(name) or (settings.get("style_packs") or {}).get(name, "")
