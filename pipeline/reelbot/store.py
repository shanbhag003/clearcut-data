"""Where drafts and state live: Cloudflare R2 in CI (free 10 GB), a local folder otherwise.

Layout:
  state.json              topic queue, telegram offset, counters, IG token
  drafts/<id>.json        storyboard, facts, caption, status (kept forever, ~5 KB each)
  videos/<id>.mp4         the reel, and videos/<id>-cover.jpg its cover; an R2 lifecycle rule
                          deletes videos/ after 30 days, by which time they live on Instagram/YouTube
  inbox/<update>.json     Telegram updates written by the Cloudflare Worker, deleted once handled
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from . import config


def draft_key(draft_id: str) -> str:
    return f"drafts/{draft_id}.json"


def video_key(draft_id: str) -> str:
    return f"videos/{draft_id}.mp4"


class LocalStore:
    def __init__(self, root: Path = config.LOCAL_STORE_DIR):
        self.root = root

    def get_json(self, key: str, default: Any = None) -> Any:
        path = self.root / key
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default

    def put_json(self, key: str, data: Any) -> None:
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def exists(self, key: str) -> bool:
        return (self.root / key).exists()

    def list_keys(self, prefix: str) -> list[str]:
        base = self.root / prefix
        return [p.relative_to(self.root).as_posix() for p in base.rglob("*") if p.is_file()] if base.exists() else []

    def delete(self, key: str) -> None:
        (self.root / key).unlink(missing_ok=True)

    def put_file(self, key: str, src: Path) -> None:
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, path)

    def get_file(self, key: str, dest: Path) -> Path:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.root / key, dest)
        return dest

    def public_url(self, key: str, expires: int = 6 * 3600) -> str:
        raise RuntimeError("Publishing needs a public video URL; configure R2 (see README).")


class R2Store:
    def __init__(self):
        import boto3

        self.bucket = config.env("R2_BUCKET")
        self.s3 = boto3.client(
            "s3",
            endpoint_url=f"https://{config.env('R2_ACCOUNT_ID')}.r2.cloudflarestorage.com",
            aws_access_key_id=config.env("R2_ACCESS_KEY_ID"),
            aws_secret_access_key=config.env("R2_SECRET_ACCESS_KEY"),
            region_name="auto",
        )

    def get_json(self, key: str, default: Any = None) -> Any:
        try:
            body = self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except self.s3.exceptions.NoSuchKey:
            return default
        return json.loads(body)

    def put_json(self, key: str, data: Any) -> None:
        self.s3.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=json.dumps(data, indent=2, ensure_ascii=False).encode(),
            ContentType="application/json",
        )

    def exists(self, key: str) -> bool:
        try:
            self.s3.head_object(Bucket=self.bucket, Key=key)
            return True
        except self.s3.exceptions.ClientError:
            return False

    def list_keys(self, prefix: str) -> list[str]:
        pages = self.s3.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=prefix)
        return [o["Key"] for page in pages for o in page.get("Contents", [])]

    def delete(self, key: str) -> None:
        self.s3.delete_object(Bucket=self.bucket, Key=key)

    def put_file(self, key: str, src: Path) -> None:
        types = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".png": "image/png"}
        content_type = types.get(Path(key).suffix)
        self.s3.upload_file(str(src), self.bucket, key, ExtraArgs={"ContentType": content_type} if content_type else None)

    def get_file(self, key: str, dest: Path) -> Path:
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.s3.download_file(self.bucket, key, str(dest))
        return dest

    def public_url(self, key: str, expires: int = 6 * 3600) -> str:
        """A time-limited link Instagram/YouTube can fetch; the bucket itself stays private."""
        return self.s3.generate_presigned_url(
            "get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=expires
        )


def get_store():
    return R2Store() if config.env("R2_BUCKET") else LocalStore()
