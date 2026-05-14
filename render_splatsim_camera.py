#!/usr/bin/env python3
"""Render a TriangleSplatting+ model from a logged SplatSim camera.

This uses the real TriangleSplatting+ renderer/rasterizer. It does not use the
CPU mesh rasterizer from SplatSim. Geometry transforms are applied in memory so
the trained object model can be rendered in the SplatSim replay frame.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import traceback
from dataclasses import asdict, dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import torch
import torchvision
from PIL import Image

from scene.cameras import MiniCam
from scene.triangle_model import TriangleModel
from triangle_renderer import render


try:
    import yaml
except Exception:  # pragma: no cover - reported at runtime if needed
    yaml = None


@dataclass
class VariantStats:
    variant: str
    geometry_variant: str
    output_path: str
    alpha_path: str | None
    depth_path: str | None
    non_background_pixels: int
    alpha_pixels: int
    mean_rgb: float
    max_rgb: float
    min_rgb: float
    success: bool
    error: str | None = None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render TriangleSplatting+ from SplatSim camera parameters."
    )
    parser.add_argument("--model_path", type=Path, required=True)
    parser.add_argument("--camera_jsonl", type=Path, required=True)
    parser.add_argument("--frame_index", type=int, required=True)
    parser.add_argument("--out_dir", type=Path, required=True)
    parser.add_argument("--iteration", type=int, default=-1)
    parser.add_argument(
        "--background",
        choices=["cfg", "white", "black"],
        default="cfg",
        help="Background color for the TriangleSplatting+ renderer.",
    )
    parser.add_argument(
        "--render_scaling",
        type=int,
        default=4,
        help="TriangleModel.scaling. render.py uses 4; keep 4 for small same-camera objects.",
    )
    parser.add_argument(
        "--object_config",
        type=Path,
        default=Path("/home/ashim/code/SplatSim/configs/object_configs/objects.yaml"),
    )
    parser.add_argument("--robot_name", default=None)
    parser.add_argument(
        "--alignment_report",
        type=Path,
        default=None,
        help="Default: <model_path>/alignment_report.json if present.",
    )
    parser.add_argument(
        "--no_pose_transform",
        action="store_true",
        help="Render raw TriangleSplatting+ model coordinates only.",
    )
    return parser.parse_args()


def load_cfg_args(model_path: Path) -> dict[str, Any]:
    cfg_path = model_path / "cfg_args"
    if not cfg_path.exists():
        return {}
    namespace: dict[str, Any] = {}
    text = cfg_path.read_text().strip()
    try:
        parsed = eval(text, {"Namespace": SimpleNamespace})
    except Exception:
        return {"raw": text}
    return vars(parsed)


def find_state_dir(model_path: Path, iteration: int) -> tuple[Path, int | None]:
    if iteration == -1:
        candidates = []
        pc_root = model_path / "point_cloud"
        if pc_root.exists():
            for path in pc_root.glob("iteration_*"):
                try:
                    candidates.append((int(path.name.split("_")[-1]), path))
                except ValueError:
                    continue
        if candidates:
            best_iter, best_path = max(candidates, key=lambda item: item[0])
            return best_path, best_iter
        if (model_path / "point_cloud_state_dict.pt").exists():
            return model_path, None
        raise FileNotFoundError(f"No point_cloud_state_dict.pt found under {model_path}")
    state_dir = model_path / "point_cloud" / f"iteration_{iteration}"
    if (state_dir / "point_cloud_state_dict.pt").exists():
        return state_dir, iteration
    if (model_path / "point_cloud_state_dict.pt").exists():
        return model_path, iteration
    raise FileNotFoundError(f"No state dict found for iteration {iteration} in {model_path}")


def load_camera_record(path: Path, frame_index: int) -> dict[str, Any]:
    with path.open() as f:
        for line in f:
            if not line.strip():
                continue
            record = json.loads(line)
            if int(record.get("frame_index", -1)) == frame_index:
                return record
    raise KeyError(f"Frame {frame_index} not found in {path}")


def quaternion_xyzw_to_matrix(quat: list[float]) -> np.ndarray:
    x, y, z, w = np.asarray(quat, dtype=np.float64).reshape(4)
    n = x * x + y * y + z * z + w * w
    if n < 1e-12:
        return np.eye(3, dtype=np.float64)
    s = 2.0 / n
    xx, yy, zz = x * x * s, y * y * s, z * z * s
    xy, xz, yz = x * y * s, x * z * s, y * z * s
    wx, wy, wz = w * x * s, w * y * s, w * z * s
    return np.array(
        [
            [1.0 - (yy + zz), xy - wz, xz + wy],
            [xy + wz, 1.0 - (xx + zz), yz - wx],
            [xz - wy, yz + wx, 1.0 - (xx + yy)],
        ],
        dtype=np.float64,
    )


def make_pose_matrix(position: list[float], orientation_xyzw: list[float]) -> np.ndarray:
    out = np.eye(4, dtype=np.float64)
    out[:3, :3] = quaternion_xyzw_to_matrix(orientation_xyzw)
    out[:3, 3] = np.asarray(position, dtype=np.float64).reshape(3)
    return out


def load_robot_transform(config_path: Path, robot_name: str) -> np.ndarray:
    if yaml is None:
        raise RuntimeError("PyYAML is required to read the SplatSim object config.")
    with config_path.open() as f:
        config = yaml.safe_load(f)
    return np.asarray(config[robot_name]["transformation"]["matrix"], dtype=np.float64).reshape(4, 4)


def load_alignment_transform(path: Path | None) -> np.ndarray:
    if path is None or not path.exists():
        return np.eye(4, dtype=np.float64)
    report = json.loads(path.read_text())
    return np.asarray(report.get("applied_transform", np.eye(4)), dtype=np.float64).reshape(4, 4)


def transform_vertices(vertices: torch.Tensor, matrix: np.ndarray) -> torch.Tensor:
    device = vertices.device
    dtype = vertices.dtype
    transform = torch.as_tensor(matrix, dtype=dtype, device=device)
    ones = torch.ones((vertices.shape[0], 1), dtype=dtype, device=device)
    homogeneous = torch.cat([vertices.detach(), ones], dim=1)
    return (homogeneous @ transform.t())[:, :3].contiguous()


def make_camera_variants(record: dict[str, Any], device: torch.device) -> dict[str, MiniCam]:
    width = int(record["image_width"])
    height = int(record["image_height"])
    fovx = float(record["FoVx"])
    fovy = float(record["FoVy"])
    znear = float(record.get("znear", 0.01))
    zfar = float(record.get("zfar", 100.0))
    wv = torch.as_tensor(record["world_view_transform"], dtype=torch.float32, device=device)
    proj = torch.as_tensor(record["projection_matrix"], dtype=torch.float32, device=device)
    full = torch.as_tensor(record["full_proj_transform"], dtype=torch.float32, device=device)

    variants = {
        "as_logged": (wv, full),
        "recomputed_full": (wv, wv @ proj),
        "transpose_logged": (wv.t().contiguous(), full.t().contiguous()),
        "inverse_world_view_recomputed": (torch.inverse(wv), torch.inverse(wv) @ proj),
    }
    return {
        name: MiniCam(width, height, fovy, fovx, znear, zfar, wv_i, full_i)
        for name, (wv_i, full_i) in variants.items()
    }


def save_depth(depth: torch.Tensor, path: Path) -> None:
    depth_np = depth.detach().float().cpu().squeeze().numpy()
    valid = np.isfinite(depth_np) & (depth_np > 0)
    if np.any(valid):
        lo = float(np.percentile(depth_np[valid], 2))
        hi = float(np.percentile(depth_np[valid], 98))
        if hi <= lo:
            hi = lo + 1e-6
        scaled = np.clip((depth_np - lo) / (hi - lo), 0.0, 1.0)
    else:
        scaled = np.zeros_like(depth_np, dtype=np.float32)
    Image.fromarray((scaled * 255.0).astype(np.uint8)).save(path)


def render_variant(
    triangles: TriangleModel,
    camera: MiniCam,
    pipeline: SimpleNamespace,
    background: torch.Tensor,
    variant: str,
    geometry_variant: str,
    out_dir: Path,
    frame_index: int,
) -> VariantStats:
    base = out_dir / f"frame_{frame_index:05d}_tsplat_{geometry_variant}_{variant}"
    output_path = base.with_suffix(".png")
    alpha_path = out_dir / f"frame_{frame_index:05d}_alpha_{geometry_variant}_{variant}.png"
    depth_path = out_dir / f"frame_{frame_index:05d}_depth_{geometry_variant}_{variant}.png"
    try:
        with torch.no_grad():
            result = render(camera, triangles, pipeline, background)
            image = result["render"].clamp(0.0, 1.0)
            alpha = result.get("rend_alpha")
            depth = result.get("surf_depth")
        torchvision.utils.save_image(image, output_path)
        if alpha is not None:
            torchvision.utils.save_image(alpha.clamp(0.0, 1.0), alpha_path)
        else:
            alpha_path = None
        if depth is not None:
            save_depth(depth, depth_path)
        else:
            depth_path = None

        image_np = image.detach().cpu().permute(1, 2, 0).numpy()
        bg_np = background.detach().cpu().numpy().reshape(1, 1, 3)
        non_bg = np.abs(image_np - bg_np).sum(axis=2) > 0.03
        alpha_pixels = 0
        if alpha is not None:
            alpha_pixels = int((alpha.detach().cpu().squeeze().numpy() > 1e-3).sum())
        return VariantStats(
            variant=variant,
            geometry_variant=geometry_variant,
            output_path=str(output_path),
            alpha_path=str(alpha_path) if alpha_path is not None else None,
            depth_path=str(depth_path) if depth_path is not None else None,
            non_background_pixels=int(non_bg.sum()),
            alpha_pixels=alpha_pixels,
            mean_rgb=float(image.mean().detach().cpu()),
            max_rgb=float(image.max().detach().cpu()),
            min_rgb=float(image.min().detach().cpu()),
            success=True,
        )
    except Exception as exc:
        return VariantStats(
            variant=variant,
            geometry_variant=geometry_variant,
            output_path=str(output_path),
            alpha_path=None,
            depth_path=None,
            non_background_pixels=0,
            alpha_pixels=0,
            mean_rgb=0.0,
            max_rgb=0.0,
            min_rgb=0.0,
            success=False,
            error=f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}",
        )


def write_reports(
    args: argparse.Namespace,
    cfg_args: dict[str, Any],
    state_dir: Path,
    loaded_iteration: int | None,
    camera_record: dict[str, Any],
    transform_info: dict[str, Any],
    stats: list[VariantStats],
    selected: VariantStats | None,
) -> None:
    debug = {
        "model_path": str(args.model_path),
        "state_dir": str(state_dir),
        "loaded_iteration": loaded_iteration,
        "frame_index": args.frame_index,
        "cfg_args": cfg_args,
        "camera_record": camera_record,
        "transform_info": transform_info,
        "variants": [asdict(s) for s in stats],
        "selected": asdict(selected) if selected is not None else None,
        "renderer": "triangle_renderer.render with TriangleRasterizer",
    }
    debug_path = args.out_dir / f"frame_{args.frame_index:05d}_debug.json"
    debug_path.write_text(json.dumps(debug, indent=2, sort_keys=True))

    lines = [
        "# TriangleSplatting+ SplatSim Camera Bridge Report",
        "",
        "This attempt uses the real TriangleSplatting+ `triangle_renderer.render` path and the CUDA triangle rasterizer.",
        "",
        "## Camera Contract",
        "",
        "TriangleSplatting+ expects a camera object with `image_width`, `image_height`, `FoVx`, `FoVy`, `world_view_transform`, `full_proj_transform`, and `camera_center`.",
        "SplatSim logs those same fields in `camera_params.jsonl`. The bridge tested the logged matrices directly and alternative transpose/inverse conventions.",
        "",
        "## Geometry Contract",
        "",
        "The trained object model is in TriangleSplatting+/COLMAP object coordinates. For same-camera replay rendering, the bridge applies the saved asset alignment transform, the logged PyBullet object pose, and the inverse robot splat transform from `objects.yaml` in memory.",
        "",
        "## Result",
        "",
    ]
    if selected is not None and selected.success and (selected.alpha_pixels > 0 or selected.non_background_pixels > 0):
        lines.extend(
            [
                f"Selected variant: `{selected.geometry_variant}/{selected.variant}`",
                f"Rendered RGB: `{selected.output_path}`",
                f"Alpha pixels: `{selected.alpha_pixels}`",
                f"Non-background pixels: `{selected.non_background_pixels}`",
            ]
        )
    else:
        lines.append("No visible successful render was produced.")
    lines.extend(
        [
            "",
            "## Variant Stats",
            "",
            "| Geometry | Camera variant | Success | Alpha px | Non-bg px | Error |",
            "| --- | --- | ---: | ---: | ---: | --- |",
        ]
    )
    for item in stats:
        err = "" if not item.error else item.error.splitlines()[0].replace("|", "\\|")
        lines.append(
            f"| {item.geometry_variant} | {item.variant} | {item.success} | {item.alpha_pixels} | {item.non_background_pixels} | {err} |"
        )
    (args.out_dir / "bridge_report.md").write_text("\n".join(lines) + "\n")

    if selected is None or not selected.success or (selected.alpha_pixels == 0 and selected.non_background_pixels == 0):
        failed = [
            "# Failed TriangleSplatting+ Same-Camera Bridge Attempt",
            "",
            "The script executed the real TriangleSplatting+ renderer but did not produce a visible image for the requested SplatSim camera.",
            "",
            "## What TriangleSplatting+ Expects",
            "",
            "- A loaded `TriangleModel` from `point_cloud_state_dict.pt`.",
            "- `MiniCam` fields: `image_width`, `image_height`, `FoVx`, `FoVy`, `world_view_transform`, `full_proj_transform`, and `camera_center`.",
            "- Matrices in the same convention as `scene.cameras.Camera`: `world_view_transform = getWorld2View2(...).transpose(0, 1)` and `full_proj_transform = world_view_transform @ projection_matrix`.",
            "",
            "## What SplatSim Provides",
            "",
            "- Logged camera matrices in `camera_params.jsonl`.",
            "- Logged PyBullet object pose for the replay frame.",
            "- Existing robot splat transform in `objects.yaml`.",
            "",
            "## Tested Conventions",
            "",
        ]
        for item in stats:
            failed.append(
                f"- `{item.geometry_variant}/{item.variant}`: success={item.success}, alpha_pixels={item.alpha_pixels}, non_background_pixels={item.non_background_pixels}"
            )
        failed.extend(
            [
                "",
                "## Next Fix",
                "",
                "If all pose-transformed variants are blank, inspect whether the SplatSim camera frame expects object geometry in robot splat coordinates or another intermediate frame. Compare the CPU mesh rasterizer's projected vertices against a small sample of transformed TriangleModel vertices using the same `full_proj_transform`.",
            ]
        )
        failed_path = args.out_dir / "FAILED_REPORT.md"
        failed_path.write_text("\n".join(failed) + "\n")


def main() -> None:
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda")

    cfg_args = load_cfg_args(args.model_path)
    state_dir, loaded_iteration = find_state_dir(args.model_path, args.iteration)
    camera_record = load_camera_record(args.camera_jsonl, args.frame_index)

    triangles = TriangleModel(int(cfg_args.get("sh_degree", 3)))
    triangles.scaling = int(args.render_scaling)
    triangles.load_parameters(str(state_dir), device="cuda")
    raw_vertices = triangles.vertices.detach().clone()

    if args.background == "white":
        bg_color = [1.0, 1.0, 1.0]
    elif args.background == "black":
        bg_color = [0.0, 0.0, 0.0]
    else:
        bg_color = [1.0, 1.0, 1.0] if bool(cfg_args.get("white_background", False)) else [0.0, 0.0, 0.0]
    background = torch.tensor(bg_color, dtype=torch.float32, device=device)
    pipeline = SimpleNamespace(convert_SHs_python=False, debug=False)
    cameras = make_camera_variants(camera_record, device)

    transform_info: dict[str, Any] = {
        "pose_transform_enabled": not args.no_pose_transform,
        "render_scaling": int(args.render_scaling),
        "background": bg_color,
    }
    geometry_variants: dict[str, torch.Tensor] = {"raw_model": raw_vertices}

    if not args.no_pose_transform:
        alignment_report = args.alignment_report or (args.model_path / "alignment_report.json")
        align = load_alignment_transform(alignment_report)
        robot_name = args.robot_name or camera_record.get("robot_name") or "robot_iphone"
        robot_transform = load_robot_transform(args.object_config, robot_name)
        object_pose = make_pose_matrix(
            camera_record["object_position"],
            camera_record["object_orientation_xyzw"],
        )
        total_transform = np.linalg.inv(robot_transform) @ object_pose @ align
        geometry_variants["splatsim_pose"] = transform_vertices(raw_vertices, total_transform)
        transform_info.update(
            {
                "alignment_report": str(alignment_report),
                "alignment_transform": align.tolist(),
                "robot_name": robot_name,
                "robot_transform": robot_transform.tolist(),
                "object_pose": object_pose.tolist(),
                "total_transform": total_transform.tolist(),
            }
        )

    stats: list[VariantStats] = []
    for geometry_name, vertices in geometry_variants.items():
        triangles.vertices = vertices.detach().clone().requires_grad_(False)
        for variant_name, camera in cameras.items():
            stat = render_variant(
                triangles,
                camera,
                pipeline,
                background,
                variant_name,
                geometry_name,
                args.out_dir,
                args.frame_index,
            )
            stats.append(stat)
            torch.cuda.empty_cache()

    successful = [s for s in stats if s.success]
    selected = None
    if successful:
        pose_successful = [
            s
            for s in successful
            if s.geometry_variant != "raw_model"
            and (s.alpha_pixels > 0 or s.non_background_pixels > 0)
        ]
        selection_pool = pose_successful or successful
        selected = max(selection_pool, key=lambda s: (s.alpha_pixels, s.non_background_pixels))
        if Path(selected.output_path).exists():
            shutil.copyfile(
                selected.output_path,
                args.out_dir / f"frame_{args.frame_index:05d}_tsplat.png",
            )
            shutil.copyfile(
                selected.output_path,
                args.out_dir / f"frame_{args.frame_index:05d}_true_tsplat.png",
            )
        if selected.alpha_path and Path(selected.alpha_path).exists():
            shutil.copyfile(
                selected.alpha_path,
                args.out_dir / f"frame_{args.frame_index:05d}_alpha.png",
            )
        if selected.depth_path and Path(selected.depth_path).exists():
            shutil.copyfile(
                selected.depth_path,
                args.out_dir / f"frame_{args.frame_index:05d}_depth.png",
            )

    write_reports(args, cfg_args, state_dir, loaded_iteration, camera_record, transform_info, stats, selected)
    if selected is None:
        raise SystemExit("No successful renderer variant.")
    print(f"Selected {selected.geometry_variant}/{selected.variant}")
    print(f"RGB: {args.out_dir / f'frame_{args.frame_index:05d}_tsplat.png'}")
    print(f"alpha_pixels={selected.alpha_pixels} non_background_pixels={selected.non_background_pixels}")


if __name__ == "__main__":
    main()
