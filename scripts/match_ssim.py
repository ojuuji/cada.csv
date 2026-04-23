#! /bin/env python3

import argparse
import matplotlib
from matplotlib import pyplot
import numpy
import os
from PIL import Image
import shutil
from skimage.color import rgb2lab
from skimage.metrics import structural_similarity as ssim


def size_is_similar(img1, img2):
    w1, h1 = img1.size
    w2, h2 = img2.size
    diff = 0.1  # 10%
    return abs(w1 - w2) / max(w1, w2) <= 0.1 and abs(h1 - h2) / max(h1, h2) <= diff


def calc_scores(img1, img2):
    arr1 = numpy.array(img1)
    arr2 = numpy.array(img2)
    # Compare only RGB channels, ignore alpha
    arr1 = arr1[..., :3]
    arr2 = arr2[..., :3]
    ssim_score = ssim(arr1, arr2, channel_axis=2, data_range=255)

    lab1 = rgb2lab(arr1).mean(axis=(0, 1))
    lab2 = rgb2lab(arr2).mean(axis=(0, 1))
    color_diff = numpy.linalg.norm(lab1 - lab2)
    norm_color_diff = color_diff / 100

    # alpha = 0.5
    # final_score = (1 - alpha) * ssim_score + alpha * (1 - norm_color_diff)
    # final_score = ssim_score - norm_color_diff
    final_score = ssim_score

    return ssim_score, norm_color_diff, final_score


def must_ask(scores):
    if len(scores) == 0:
        return True
    if len(scores) == 1:
        return scores[0]["ssim_score"] < 0.8 or scores[0]["color_diff"] > 0.02
    if scores[0]["ssim_score"] > 0.8 and scores[0]["color_diff"] < 0.03:
        return False
    if scores[0]["ssim_score"] > 0.6 and scores[0]["color_diff"] < 0.02:
        return False
    return True
    # or scores[0]["score"] - scores[1]["score"] < 0.1


def show_chunk(extracted_img, scores, rows, columns, next, prev):
    next_idx = -1
    prev_idx = -2

    rows += 1
    fig, axes = pyplot.subplots(rows, columns, figsize=(15, 11))

    ax_extracted = pyplot.subplot2grid((rows, columns), (0, 0), colspan=columns // 3)
    ax_extracted.imshow(extracted_img)
    ax_extracted.set_title("Extracted")
    ax_extracted.axis("off")
    indexes = {ax_extracted: 0}

    ax_prev = pyplot.subplot2grid((rows, columns), (0, columns // 3), colspan=columns // 3)
    if prev > 0:
        ax_prev.set_title(f"Prev ({prev} images)")
        indexes[ax_prev] = prev_idx
    else:
        ax_prev.set_title("No prev images")
        ax_prev.axis("off")

    ax_next = pyplot.subplot2grid((rows, columns), (0, 2 * (columns // 3)), colspan=columns // 3)
    if next > 0:
        ax_next.set_title(f"Next ({next} image{'' if 1 == next else 's'})")
        indexes[ax_next] = next_idx
    else:
        ax_next.set_title("No next images")
        ax_next.axis("off")

    i = 1
    for score in scores:
        x, y = (i - 1) // columns + 1, (i - 1) % columns
        axes[x, y].imshow(score['img'])  # type: ignore
        details = f"{score['score']:.3f} ({score['ssim_score']:.3f}/{score['color_diff']:.3f})"
        axes[x, y].set_title(f"#{i}: {details}")  # type: ignore
        indexes[axes[x, y]] = i  # type: ignore
        i = i + 1

    for ax in axes.flat:  # type: ignore
        ax.axis("off")

    selected = 0

    def on_click(event):
        nonlocal selected
        if event.inaxes in indexes:
            selected = indexes[event.inaxes]
            pyplot.close(fig)

    fig.canvas.mpl_connect("button_press_event", on_click)

    manager = pyplot.get_current_fig_manager()
    manager.window.wm_geometry("+400+0")  # type: ignore

    pyplot.tight_layout()
    pyplot.show()

    if 0 < selected <= len(scores):
        return scores[selected - 1]["name"], scores[selected - 1]["ssim_score"], 0

    return None, -1, 1 if selected == next_idx else -1 if selected == prev_idx else 0


def ask(extracted_img, scores):
    rows = 2
    columns = 6
    cells = rows * columns
    start = 0

    while True:
        chunk = scores[start: start + cells]
        next = max(0, min(cells, len(scores) - start - cells))
        prev = 0 if start == 0 else cells
        best_match, best_score, step = show_chunk(extracted_img, chunk, rows, columns, next, prev)
        if step == 0:
            return best_match, best_score
        start += cells * step

    return None, -1


def open_image(path):
    # return Image.open(extracted_compare_path).convert("RGBA")

    img_rgba = Image.open(path).convert("RGBA")
    background = Image.new("RGB", img_rgba.size, (255, 255, 255))
    img_rgb = Image.alpha_composite(background.convert("RGBA"), img_rgba).convert("RGB")

    return img_rgb


def find_best_match(extracted_name, extracted_img, exported, flags):
    for second_pass in [False, True]:
        if not second_pass and "skip-first" in flags:
            continue

        scores = []

        for name, exported_data in exported.items():
            exported_img = exported_data["img"]
            if second_pass or size_is_similar(exported_img, extracted_img):
                img = extracted_img.resize(exported_img.size, Image.LANCZOS)  # type: ignore
                ssim_score, color_diff, score = calc_scores(exported_img, img)
                scores.append({
                    "ssim_score": ssim_score,
                    "color_diff": color_diff,
                    "score": score,
                    "name": name,
                    "img": exported_img,
                })

        if len(scores) > 0:
            scores = sorted(scores, key=lambda x: x["score"], reverse=True)
            best_match, best_score = None, -1

            if must_ask(scores):
                if "auto" not in flags and (second_pass or "auto-first" not in flags):
                    best_match, best_score = ask(extracted_img, scores)
            else:
                best_match, best_score = scores[0]["name"], scores[0]["score"]

            if best_match is not None:
                return best_match, best_score

        if not second_pass:
            print(f":: doing second pass for {extracted_name} ...")

    return None, -1


def match(dir, flags):
    exported_compare_dir = os.path.join(dir, "pieces-extracted-match_ssim")
    if os.path.exists(exported_compare_dir):
        exported_dir = exported_compare_dir
        extracted_compare_dir = os.path.join(dir, "pieces-extracted-trimmed")
    else:
        exported_dir = os.path.join(dir, "pieces-exported")
        exported_compare_dir = os.path.join(dir, "pieces-exported-trimmed-sharp-renamed")
        extracted_compare_dir = os.path.join(dir, "pieces-extracted-trimmed-sharp")

    extracted_dir = os.path.join(dir, "pieces-extracted-trimmed")

    output_dir = os.path.join(dir, "pieces-extracted")

    os.makedirs(output_dir, exist_ok=True)

    # Build exported index
    exported = {}
    for f in os.listdir(exported_compare_dir):
        if f.lower().endswith(".png"):
            name = os.path.splitext(f)[0]
            path = os.path.join(exported_compare_dir, f)
            img = open_image(path)
            exported[name] = {"path": path, "img": img}

    # Match extracted
    for f in os.listdir(extracted_compare_dir):
        if not f.lower().endswith(".png"):
            continue

        extracted_compare_path = os.path.join(extracted_compare_dir, f)
        extracted_img = open_image(extracted_compare_path)
        best_match, best_score = find_best_match(f, extracted_img, exported, flags)

        extracted_path = os.path.join(extracted_dir, f)
        if best_match is None:
            dst = os.path.join(output_dir, f)
            shutil.copy2(extracted_path, dst)
            print(f"{f} -> {dst} (nothing matched)")
        else:
            # Copy with new name
            dst = os.path.join(output_dir, f"{best_match}_{os.path.splitext(f)[0]}.png")
            shutil.copy2(extracted_path, dst)

            exported_src = os.path.join(exported_dir, f"{best_match}.png")
            exported_dst = os.path.join(output_dir, f"{best_match}-exported.png")
            shutil.copy2(exported_src, exported_dst)

            print(f"{f} -> {dst} (SSIM={best_score:.3f}), exported: {exported_dst}")


if __name__ == '__main__':
    matplotlib.use("TkAgg")

    parser = argparse.ArgumentParser(description="match-ssim", add_help=False)
    parser.add_argument("--skip-first", action="store_true", help="skip first pass")
    parser.add_argument("--auto-first", action="store_true", help="do not ask to pick matches on first pass")
    parser.add_argument("--auto", action="store_true", help="do not ask to pick matches at all")
    parser.add_argument('dir', metavar='<dir>', help="directory of the set")
    args = parser.parse_args()

    flags = []
    if args.skip_first:
        flags += ["skip-first"]
    if args.auto_first:
        flags += ["auto-first"]
    if args.auto:
        flags += ["auto"]

    match(args.dir, flags)
