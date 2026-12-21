"""Mākslīgi failu piemēri, kas neprasa datubāzi vai personīgus foto."""
from io import BytesIO
import unittest
from unittest.mock import patch

from PIL import Image
from starlette.datastructures import UploadFile

import images


def upload(content):
    return UploadFile(BytesIO(content), filename="paraugs.jpg", size=len(content))


class ImageTests(unittest.TestCase):
    def test_formats(self):
        for fmt in ("JPEG", "PNG", "WEBP", "HEIF"):
            with self.subTest(fmt=fmt):
                file = BytesIO()
                Image.new("RGB", (1320, 660), "green").save(file, fmt)
                stored = images.from_form({"image": upload(file.getvalue())})
                raw = images.jpeg(stored)
                self.assertLessEqual(len(raw), 200 * 1024)
                with Image.open(BytesIO(raw)) as photo:
                    self.assertEqual(photo.format, "JPEG")
                    self.assertEqual(photo.size, (1024, 512))

    def test_orientation_and_metadata(self):
        file = BytesIO()
        exif = Image.Exif()
        exif[274] = 6
        exif[315] = "Metadata marker"
        Image.new("RGB", (120, 80)).save(file, "JPEG", exif=exif)
        raw = images.jpeg(images.from_form({"image": upload(file.getvalue())}))
        with Image.open(BytesIO(raw)) as photo:
            self.assertEqual(photo.size, (80, 120))
            self.assertFalse(photo.getexif())
            self.assertNotIn(b"Metadata marker", raw)

    def test_reject_invalid_images(self):
        for data in ({"image": upload(b"<svg></svg>")}, {"image": upload(b"")},
                     {"image": "data:image/jpeg;base64,abc"}, {"image_url": "data:image/svg+xml,test"},
                     {"image_url": "https://example.invalid/a.jpg"}):
            with self.assertRaises(ValueError):
                images.from_form(data)
        file = BytesIO()
        Image.new("RGB", (10, 10)).save(file, "PNG")
        with patch.object(images, "MAX_PIXELS", 99), self.assertRaisesRegex(ValueError, "megapikseļiem"):
            images.from_form({"image": upload(file.getvalue())})
        with patch.object(images, "MAX_FILE", 1), self.assertRaisesRegex(ValueError, "10 MiB"):
            images.from_form({"image": upload(file.getvalue())})
