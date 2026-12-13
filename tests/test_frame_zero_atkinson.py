import ast
import unittest
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
DISPLAY = ROOT / "frame-zero" / "display.py"


def load_dither_image():
    tree = ast.parse(DISPLAY.read_text())
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "dither_image"
    )
    namespace = {"Image": Image}
    exec(
        compile(ast.Module(body=[function], type_ignores=[]), str(DISPLAY), "exec"),
        namespace,
    )
    return namespace["dither_image"]


def flattened_data(image):
    try:
        return image.get_flattened_data()
    except AttributeError:
        return image.getdata()


class FrameZeroAtkinsonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dither_image = staticmethod(load_dither_image())

    def test_output_colors_are_members_of_the_act_palette(self):
        palette = [
            (255, 255, 255),
            (0, 0, 0),
            (255, 0, 0),
            (0, 255, 0),
            (0, 0, 255),
            (255, 255, 0),
        ]
        source = Image.new("RGB", (3, 3))
        source.putdata([(128, 128, 128)] * 9)

        output = self.dither_image(source, palette)

        self.assertEqual(output.mode, "RGB")
        self.assertEqual(output.size, source.size)
        self.assertTrue(set(flattened_data(output)).issubset(set(palette)))

    def test_exact_palette_pixels_are_preserved(self):
        palette = [(0, 0, 0), (255, 255, 255)]
        source = Image.new("RGB", (2, 1))
        source.putdata(palette)

        output = self.dither_image(source, palette)

        self.assertEqual(list(flattened_data(output)), palette)

    def test_error_diffuses_to_atkinson_neighbors(self):
        palette = [(0, 0, 0), (255, 255, 255)]
        source = Image.new("RGB", (4, 2), (128, 128, 128))

        output = self.dither_image(source, palette)

        self.assertEqual(
            list(flattened_data(output)),
            [
                (255, 255, 255),
                (0, 0, 0),
                (0, 0, 0),
                (255, 255, 255),
                (0, 0, 0),
                (255, 255, 255),
                (255, 255, 255),
                (0, 0, 0),
            ],
        )

    def test_empty_palette_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "empty palette"):
            self.dither_image(Image.new("RGB", (1, 1)), [])

    def test_source_no_longer_uses_floyd_steinberg(self):
        source = DISPLAY.read_text()
        self.assertNotIn("FLOYD_STEINBERG", source)
        self.assertIn("Atkinson dithering", source)


if __name__ == "__main__":
    unittest.main()
