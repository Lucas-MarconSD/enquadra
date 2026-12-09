from PIL import Image, ImageOps
from core.layout_engine.page_layout import PageLayout


class PageComposer:
    """Composes a physical page with placed photos."""

    @staticmethod
    def _fit_to_slot(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
        """
        Ajusta a foto ao tamanho do slot. Se a orientação da foto (retrato/paisagem)
        for oposta à do slot, gira 90° automaticamente para aproveitar toda a área
        sem cortar as extremidades.
        """
        iw, ih = img.size
        if iw > 0 and ih > 0 and target_w > 0 and target_h > 0:
            img_is_landscape = iw > ih
            slot_is_landscape = target_w > target_h
            if iw != ih and target_w != target_h and img_is_landscape != slot_is_landscape:
                img = img.transpose(Image.Transpose.ROTATE_270)

        if img.size != (target_w, target_h):
            img = ImageOps.fit(img, (target_w, target_h), Image.Resampling.LANCZOS)
        return img

    @staticmethod
    def compose(page: PageLayout) -> Image.Image:
        """
        Creates a new canvas for the page and pastes all placed photos onto it.
        Returns the final PIL Image ready to be saved.
        """
        canvas = Image.new("RGB", (page.width_px, page.height_px), "white")

        for p in page.placed_photos:
            img = PageComposer._fit_to_slot(p.image, p.width_px, p.height_px)
            canvas.paste(img, (p.x_px, p.y_px))

        canvas.info["dpi"] = (page.dpi, page.dpi)
        return canvas
