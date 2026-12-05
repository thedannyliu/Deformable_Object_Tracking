"""One ImageNet-C corruption per category (noise, blur, weather, digital).

Copied from external/DiTracker/robustness/ImageNet-C (Apache 2.0). The full benchmark has 15; motion blur and snow
need ImageMagick, and others assume 224x224 images.
"""
from io import BytesIO

import cv2
import numpy as np
import skimage as sk
from PIL import Image


def gaussian_noise(x, severity):
    c = [.08, .12, 0.18, 0.26, 0.38][severity - 1]
    x = x / 255.
    return np.clip(x + np.random.normal(size=x.shape, scale=c), 0, 1) * 255


def defocus_blur(x, severity):
    radius, alias_blur = [(3, 0.1), (4, 0.5), (6, 0.5), (8, 0.5), (10, 0.5)][severity - 1]
    L = np.arange(-8, 8 + 1) if radius <= 8 else np.arange(-radius, radius + 1)
    ksize = (3, 3) if radius <= 8 else (5, 5)
    X, Y = np.meshgrid(L, L)
    disk = np.array((X ** 2 + Y ** 2) <= radius ** 2, dtype=np.float32)
    disk = cv2.GaussianBlur(disk / disk.sum(), ksize=ksize, sigmaX=alias_blur)
    return np.clip(cv2.filter2D(x / 255., -1, disk), 0, 1) * 255


def brightness(x, severity):
    c = [.1, .2, .3, .4, .5][severity - 1]
    x = sk.color.rgb2hsv(x / 255.)
    x[:, :, 2] = np.clip(x[:, :, 2] + c, 0, 1)
    return np.clip(sk.color.hsv2rgb(x), 0, 1) * 255


def jpeg_compression(x, severity):
    c = [25, 18, 15, 10, 7][severity - 1]
    output = BytesIO()
    Image.fromarray(x).save(output, "JPEG", quality=c)
    return np.array(Image.open(output))


CORRUPTIONS = {f.__name__: f for f in (gaussian_noise, defocus_blur, brightness, jpeg_compression)}
