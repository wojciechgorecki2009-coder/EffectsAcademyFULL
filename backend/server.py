from fastapi import FastAPI, APIRouter, HTTPException, Header, UploadFile, File, Form, Request
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import json
import logging
import shutil
import uuid
import re
import mimetypes
import asyncio
import smtplib
import ssl
import time
import requests
import io
import secrets
import base64
import subprocess
import tempfile
import unicodedata
import hashlib
import hmac
import ipaddress
import socket
from collections import defaultdict, deque
from email.message import EmailMessage
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from datetime import datetime, timezone
from urllib.parse import quote, urlencode, urljoin, urlsplit
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError
import jwt
import stripe
from google.oauth2 import id_token as google_id_token
from google.auth.transport import requests as google_requests


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

UPLOAD_DIR = ROOT_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

USE_MOCK_DB = os.environ.get("USE_MOCK_DB") == "1"
JWT_SECRET = os.environ.get("JWT_SECRET", "effects-academy-local-preview" if USE_MOCK_DB else "")
UPLOAD_PASSWORD = os.environ.get("UPLOAD_PASSWORD", "local-preview-only" if USE_MOCK_DB else "")
LOCAL_PREVIEW_UPLOAD_PASSWORDS = {UPLOAD_PASSWORD}
if USE_MOCK_DB:
    # Keep the original local uploader password working for preview/testing only.
    LOCAL_PREVIEW_UPLOAD_PASSWORDS.add("EffectsAcademy2026Base44")
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
STRIPE_PRICE_ID = os.environ.get("STRIPE_PRICE_ID", "")
STRIPE_TWITCH_COUPON_ID = os.environ.get("STRIPE_TWITCH_COUPON_ID", "")
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://127.0.0.1:4173").rstrip("/")
GOOGLE_LOGIN_URI = os.environ.get(
    "GOOGLE_LOGIN_URI",
    f"{FRONTEND_URL}/api/auth/google/callback",
)
TWITCH_CLIENT_ID = os.environ.get("TWITCH_CLIENT_ID", "")
TWITCH_CLIENT_SECRET = os.environ.get("TWITCH_CLIENT_SECRET", "")
TWITCH_REDIRECT_URI = os.environ.get("TWITCH_REDIRECT_URI", "")
TWITCH_BROADCASTER_LOGIN = os.environ.get("TWITCH_BROADCASTER_LOGIN", "mrbit1000")
TWITCH_BROADCASTER_ID = os.environ.get("TWITCH_BROADCASTER_ID", "")
TWITCH_DISCOUNT_PERCENT = int(os.environ.get("TWITCH_DISCOUNT_PERCENT", "15"))
TWITCH_DISCOUNT_ELIGIBLE_SECONDS = int(os.environ.get("TWITCH_DISCOUNT_ELIGIBLE_SECONDS", str(7 * 24 * 60 * 60)))
DMCA_TO_EMAIL = os.environ.get("DMCA_TO_EMAIL", "EffectsAcademy2026@hotmail.com")
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USERNAME = os.environ.get("SMTP_USERNAME", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_FROM_EMAIL = os.environ.get("SMTP_FROM_EMAIL", SMTP_USERNAME)
SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "1") == "1"
SMTP_USE_SSL = os.environ.get("SMTP_USE_SSL", "0") == "1"
UPLOADER_EMAILS = {item.strip().lower() for item in os.environ.get("UPLOADER_EMAILS", "").split(",") if item.strip()}
ADMIN_EMAILS = {item.strip().lower() for item in os.environ.get("ADMIN_EMAILS", "").split(",") if item.strip()}
MANUAL_PREMIUM_EMAILS = {item.strip().lower() for item in os.environ.get("MANUAL_PREMIUM_EMAILS", "").split(",") if item.strip()}
DEFAULT_STATS_PREMIUM_EXCLUDED_EMAILS = {
    "limetelly200@gmail.com",
    "wojciechgorecki2009@gmail.com",
    "rockstarsc1981@gmail.com",
    "mrbitisrich@gmail.com",
    "mrbityt2000@gmail.com",
}
STATS_PREMIUM_EXCLUDED_EMAILS = DEFAULT_STATS_PREMIUM_EXCLUDED_EMAILS | {
    item.strip().lower()
    for item in os.environ.get("STATS_PREMIUM_EXCLUDED_EMAILS", "").split(",")
    if item.strip()
}
TEMP_MOD_EMAILS = {item.strip().lower() for item in os.environ.get("TEMP_MOD_EMAILS", "").split(",") if item.strip()}
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_BYTES", str(100 * 1024 * 1024)))
S3_BUCKET = os.environ.get("S3_BUCKET", "")
S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL", "") or None
S3_REGION = os.environ.get("S3_REGION", "auto")
S3_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY_ID", "")
S3_SECRET_ACCESS_KEY = os.environ.get("S3_SECRET_ACCESS_KEY", "")
S3_PUBLIC_BASE_URL = os.environ.get("S3_PUBLIC_BASE_URL", "").rstrip("/")
USE_OBJECT_STORAGE = bool(S3_BUCKET and S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY)
FAL_KEY = os.environ.get("FAL_KEY", "")
FAL_IMAGE_FREE_MODEL = os.environ.get("FAL_IMAGE_FREE_MODEL", "fal-ai/nano-banana/edit")
FAL_IMAGE_PREMIUM_MODEL = os.environ.get("FAL_IMAGE_PREMIUM_MODEL", "fal-ai/nano-banana/edit")
FAL_IMAGE_OUTPUT_FORMAT = os.environ.get("FAL_IMAGE_OUTPUT_FORMAT", "png").lower()
FAL_IMAGE_ASPECT_RATIO = os.environ.get("FAL_IMAGE_ASPECT_RATIO", "auto")
FAL_IMAGE_PREMIUM_RESOLUTION = os.environ.get("FAL_IMAGE_PREMIUM_RESOLUTION", "1K")
FAL_IMAGE_SAFETY_TOLERANCE = os.environ.get("FAL_IMAGE_SAFETY_TOLERANCE", "4")
FAL_IMAGE_MAX_DIMENSION = int(os.environ.get("FAL_IMAGE_MAX_DIMENSION", "1024"))
FAL_IMAGE_JPEG_QUALITY = int(os.environ.get("FAL_IMAGE_JPEG_QUALITY", "85"))
FAL_QUEUE_BASE_URL = os.environ.get("FAL_QUEUE_BASE_URL", "https://queue.fal.run").rstrip("/")
FAL_STATUS_POLL_SECONDS = float(os.environ.get("FAL_STATUS_POLL_SECONDS", "1.5"))
FAL_STATUS_MAX_POLLS = int(os.environ.get("FAL_STATUS_MAX_POLLS", "80"))
AI_IMAGE_MAX_BYTES = int(os.environ.get("AI_IMAGE_MAX_BYTES", str(8 * 1024 * 1024)))
PREMIUM_DOWNLOAD_LINK_TTL_SECONDS = int(os.environ.get("PREMIUM_DOWNLOAD_LINK_TTL_SECONDS", str(10 * 60)))
# Premium videos are watch-only: they stream through the API with short-lived, per-user tokens.
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".m4v"}
MAX_VIDEO_UPLOAD_BYTES = int(os.environ.get("MAX_VIDEO_UPLOAD_BYTES", str(4 * 1024 * 1024 * 1024)))
VIDEO_STREAM_TOKEN_TTL_SECONDS = int(os.environ.get("VIDEO_STREAM_TOKEN_TTL_SECONDS", str(45 * 60)))
VIDEO_STREAM_CHUNK_BYTES = 4 * 1024 * 1024
# Lower-quality copies made in the background so viewers can pick a resolution.
VIDEO_TRANSCODE_ENABLED = os.environ.get("VIDEO_TRANSCODE", "1") != "0"
VIDEO_RENDITION_HEIGHTS = sorted(
    {int(x) for x in os.environ.get("VIDEO_RENDITIONS", "1080,720,480,360").split(",") if x.strip().isdigit()},
    reverse=True,
)
# Optional: with a Google API key, Drive imports use the official Drive API.
GOOGLE_DRIVE_API_KEY = os.environ.get("GOOGLE_DRIVE_API_KEY", "")
PREMIUM_TERMS_VERSION = os.environ.get("PREMIUM_TERMS_VERSION", "2026-09-18")
PREMIUM_TERMS_PREVIEW_EMAILS = {"limetelly200@gmail.com"}
PREMIUM_MONTHLY_CURRENCY = os.environ.get("PREMIUM_MONTHLY_CURRENCY", "usd").lower()
STRIPE_REVENUE_CACHE_SECONDS = int(os.environ.get("STRIPE_REVENUE_CACHE_SECONDS", str(5 * 60)))
STRIPE_SUBSCRIPTION_REVENUE_CACHE = {}
STRIPE_USER_SUBSCRIPTION_STATS_CACHE = {}
STRIPE_DIRECT_SUBSCRIPTION_STATS_CACHE = {"expires_at": 0, "stats": None}

s3 = None
if USE_OBJECT_STORAGE:
    import boto3
    from botocore.client import Config as BotoConfig

    s3 = boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT_URL,
        region_name=S3_REGION,
        aws_access_key_id=S3_ACCESS_KEY_ID,
        aws_secret_access_key=S3_SECRET_ACCESS_KEY,
        config=BotoConfig(signature_version="s3v4"),
    )

if STRIPE_SECRET_KEY:
    stripe.api_key = STRIPE_SECRET_KEY

if USE_MOCK_DB:
    from mongomock_motor import AsyncMongoMockClient

    client = AsyncMongoMockClient()
    db = client[os.environ.get("DB_NAME", "effects_academy_local")]
else:
    mongo_url = os.environ['MONGO_URL']
    client = AsyncIOMotorClient(mongo_url)
    db = client[os.environ['DB_NAME']]

app = FastAPI()
api_router = APIRouter(prefix="/api")
RATE_LIMITS = defaultdict(deque)


def require_env(name: str, value: str) -> None:
    if not value:
        raise RuntimeError(f"{name} must be configured outside local preview mode")


if not USE_MOCK_DB:
    require_env("JWT_SECRET", JWT_SECRET)
    require_env("GOOGLE_CLIENT_ID", GOOGLE_CLIENT_ID)
    require_env("FRONTEND_URL", FRONTEND_URL)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_iso_datetime(value: str = "") -> Optional[datetime]:
    if not value:
        return None
    try:
        normalized = value.strip().replace("Z", "+00:00")
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except ValueError:
        return None


def is_youtube_url(url: str = "") -> bool:
    return bool(re.match(r"^https?://(www\.)?(youtube\.com|youtu\.be)/", (url or "").strip(), re.IGNORECASE))


def normalize_asset_video_payload(data: dict) -> dict:
    if data.get("category") != "Videos":
        return data
    if not is_youtube_url(data.get("external_url", "")):
        raise HTTPException(400, "Videos require a valid YouTube link")
    data["file_url"] = ""
    data["original_filename"] = ""
    data["is_updated"] = False
    data["updated_at"] = ""
    return data


def is_video_filename(value: str = "") -> bool:
    return Path(urlsplit(value or "").path).suffix.lower() in VIDEO_EXTENSIONS


def youtube_video_id(url: str = "") -> str:
    if not is_youtube_url(url):
        return ""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if host.endswith("youtu.be"):
        candidate = parts.path.strip("/").split("/")[0]
    else:
        match = re.search(r"(?:^|&)v=([^&]+)", parts.query or "")
        candidate = match.group(1) if match else ""
        if not candidate:
            match = re.match(r"^/(?:shorts|embed|live|v)/([^/?#]+)", parts.path or "")
            candidate = match.group(1) if match else ""
    return candidate if re.fullmatch(r"[A-Za-z0-9_-]{6,20}", candidate or "") else ""


def drive_file_id(url: str = "") -> str:
    value = (url or "").strip()
    if not re.match(r"^https?://(drive|docs)\.google\.com/", value, re.IGNORECASE):
        return ""
    match = re.search(r"/(?:file/)?d/([A-Za-z0-9_-]{10,})", value) or re.search(r"[?&]id=([A-Za-z0-9_-]{10,})", value)
    return match.group(1) if match else ""


def normalize_premium_video_payload(data: dict) -> dict:
    """A premium video is a Premium asset played only in the site's own player.
    Its source is an uploaded video, a Google Drive link (copied into storage
    in the background) or a YouTube link (played through YouTube's embed)."""
    if not data.get("is_video") or data.get("category") != "Premium":
        data["is_video"] = False
        return data
    file_url = data.get("file_url") or ""
    link = (data.get("external_url") or "").strip()
    has_video_file = file_url.startswith("/api/uploads/") and is_video_filename(file_url)
    if youtube_video_id(link):
        data["video_source"] = "youtube"
        data["file_url"] = ""
        data["original_filename"] = ""
    elif drive_file_id(link):
        data["video_source"] = "drive"
        if not has_video_file:
            data["file_url"] = ""
    elif has_video_file:
        data["video_source"] = "upload"
        data["external_url"] = ""
    else:
        raise HTTPException(400, "Premium videos need an uploaded video, a Google Drive link or a YouTube link")
    data["external_url"] = link if data["video_source"] != "upload" else ""
    data["is_updated"] = False
    data["updated_at"] = ""
    return data


def utc_day_from_ts(timestamp: Optional[float] = None) -> str:
    current = timestamp if timestamp is not None else time.time()
    return datetime.fromtimestamp(current, timezone.utc).strftime("%Y-%m-%d")


def day_range(days: int) -> List[str]:
    today = datetime.now(timezone.utc)
    return [
        datetime.fromtimestamp(today.timestamp() - offset * 86400, timezone.utc).strftime("%Y-%m-%d")
        for offset in range(days - 1, -1, -1)
    ]


def enforce_rate_limit(request: Request, bucket: str, limit: int = 5, window_seconds: int = 300) -> None:
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",", 1)[0].strip() or request.client.host if request.client else "unknown"
    key = f"{bucket}:{ip}"
    current = time.time()
    hits = RATE_LIMITS[key]
    while hits and current - hits[0] > window_seconds:
        hits.popleft()
    if len(hits) >= limit:
        raise HTTPException(status_code=429, detail="Too many attempts. Please wait a few minutes and try again.")
    hits.append(current)


def role_for_email(email: str, existing_role: str = "Viewer") -> str:
    normalized = (email or "").strip().lower()
    if normalized in ADMIN_EMAILS:
        return "Admin"
    if normalized in UPLOADER_EMAILS:
        return "Uploader"
    if normalized in TEMP_MOD_EMAILS:
        return "Temp Mod"
    if existing_role == "Temp Mod":
        return "Viewer"
    return existing_role if existing_role in {"Admin", "Uploader", "Viewer"} else "Viewer"


def email_has_manual_premium(email: str = "") -> bool:
    return (email or "").strip().lower() in MANUAL_PREMIUM_EMAILS


def email_excluded_from_premium_stats(email: str = "") -> bool:
    return (email or "").strip().lower() in STATS_PREMIUM_EXCLUDED_EMAILS


def twitch_redirect_uri() -> str:
    return TWITCH_REDIRECT_URI or f"{FRONTEND_URL}/api/twitch/callback"


def twitch_configured() -> bool:
    return bool(TWITCH_CLIENT_ID and TWITCH_CLIENT_SECRET and twitch_redirect_uri())


def twitch_discount_valid(user: Optional[dict]) -> bool:
    if not user or not user.get("twitch_subscribed"):
        return False
    checked_at = float(user.get("twitch_subscription_checked_at_ts") or 0)
    return checked_at > 0 and time.time() - checked_at <= TWITCH_DISCOUNT_ELIGIBLE_SECONDS


def public_premium_promotion(promo: Optional[dict]) -> Optional[dict]:
    if not promo:
        return None
    percent = int(promo.get("percent_off") or promo.get("percent") or 0)
    if percent <= 0:
        return None
    return {
        "id": promo.get("id", ""),
        "name": promo.get("name", "Premium promotion"),
        "percent_off": percent,
        "starts_at": promo.get("starts_at", ""),
        "ends_at": promo.get("ends_at", ""),
        "duration": promo.get("duration", "once"),
    }


def promotion_is_enabled(promo: dict) -> bool:
    enabled = promo.get("enabled", True)
    if enabled is False:
        return False
    if isinstance(enabled, str) and enabled.strip().lower() in {"false", "0", "no", "off", "disabled"}:
        return False
    return True


async def active_premium_promotion() -> Optional[dict]:
    now = datetime.now(timezone.utc)
    docs = await db.premium_promotions.find(
        {},
        {"_id": 0},
    ).sort("created_at", -1).to_list(100)
    for doc in docs:
        if not promotion_is_enabled(doc):
            continue
        percent = int(doc.get("percent_off") or doc.get("percent") or 0)
        if percent <= 0:
            continue
        starts_at = parse_iso_datetime(doc.get("starts_at", ""))
        ends_at = parse_iso_datetime(doc.get("ends_at", ""))
        if not starts_at:
            starts_at = parse_iso_datetime(doc.get("created_at", "")) or now
        if not ends_at:
            continue
        if starts_at <= now <= ends_at:
            doc["percent_off"] = percent
            return doc
    return None


async def stripe_coupon_for_promotion(promotion: dict) -> str:
    existing_coupon_id = (promotion.get("stripe_coupon_id") or "").strip()
    if existing_coupon_id:
        return existing_coupon_id
    percent = int(promotion.get("percent_off") or 0)
    if percent < 1 or percent > 95:
        raise HTTPException(status_code=400, detail="Promotion percent must be between 1 and 95")
    duration = promotion.get("duration", "once")
    if duration not in {"once", "forever"}:
        duration = "once"
    coupon = stripe.Coupon.create(
        percent_off=percent,
        duration=duration,
        name=promotion.get("name") or f"Effects Academy {percent}% promotion",
        metadata={"premium_promotion_id": promotion.get("id", "")},
    )
    await db.premium_promotions.update_one(
        {"id": promotion.get("id")},
        {"$set": {"stripe_coupon_id": coupon.id, "updated_at": now_iso()}},
    )
    return coupon.id


def create_session_token(user_id: str) -> str:
    if not JWT_SECRET:
        raise HTTPException(status_code=503, detail="JWT_SECRET is not configured")
    payload = {
        "sub": user_id,
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "exp": int(datetime.now(timezone.utc).timestamp()) + 60 * 60 * 24 * 30,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def public_user(user: dict) -> dict:
    manual_premium = email_has_manual_premium(user.get("email", ""))
    premium_cancel_at_period_end = False if manual_premium else bool(user.get("premium_cancel_at_period_end"))
    premium_cancelled = False if manual_premium else bool(user.get("premium_cancelled"))
    can_delete = user_is_staff(user)
    can_upload = can_delete or user_is_temp_mod(user)
    return {
        "id": user["id"],
        "email": user.get("email", ""),
        "name": user.get("name", ""),
        "picture": user.get("picture", ""),
        "role": user.get("role", "Viewer"),
        "premium_status": "active" if manual_premium else user.get("premium_status", "inactive"),
        "premium_cancel_at_period_end": premium_cancel_at_period_end,
        "premium_cancelled": premium_cancelled,
        "manual_premium": manual_premium,
        "twitch_login": user.get("twitch_login", ""),
        "twitch_subscribed": bool(user.get("twitch_subscribed")),
        "twitch_subscription_checked_at": user.get("twitch_subscription_checked_at", ""),
        "twitch_discount_eligible": twitch_discount_valid(user),
        "twitch_discount_percent": TWITCH_DISCOUNT_PERCENT,
        "extension_device_linked": bool(user.get("extension_device_id")),
        "extension_device_linked_at": user.get("extension_device_linked_at", ""),
        "premium_terms_version": PREMIUM_TERMS_VERSION,
        "premium_terms_accepted": has_accepted_premium_terms(user),
        "premium_terms_accepted_at": user.get("premium_terms_accepted_at", ""),
        "premium_terms_required": premium_terms_required(user),
        "can_upload": can_upload,
        "can_delete": can_delete,
    }


def stripe_active_status(status: str = "") -> bool:
    return status in {"active", "trialing"}


def stripe_plain(value):
    if hasattr(value, "to_dict_recursive"):
        try:
            return value.to_dict_recursive()
        except Exception:
            pass
    if hasattr(value, "to_dict"):
        try:
            return value.to_dict()
        except Exception:
            pass
    return value


def stripe_get(value, key: str, default=None):
    if value is None:
        return default
    if isinstance(value, dict):
        return value.get(key, default)
    try:
        if hasattr(value, "get"):
            return value.get(key, default)
    except Exception:
        pass
    if hasattr(value, key):
        try:
            return getattr(value, key)
        except Exception:
            pass
    plain = stripe_plain(value)
    if isinstance(plain, dict):
        return plain.get(key, default)
    return default


def stripe_list_data(value) -> list:
    data = stripe_get(value, "data", [])
    return list(data or [])


def subscription_is_cancelled(subscription: Optional[object]) -> bool:
    if not subscription:
        return False
    return bool(
        stripe_get(subscription, "ended_at")
        or stripe_get(subscription, "status") in {"canceled", "incomplete_expired", "unpaid"}
    )


def subscription_grants_premium(subscription: Optional[object]) -> bool:
    if not subscription:
        return False
    return stripe_active_status(stripe_get(subscription, "status", ""))


def subscription_monthly_revenue_cents(subscription: Optional[object]) -> tuple[int, str]:
    try:
        if not subscription or not subscription_grants_premium(subscription):
            return 0, PREMIUM_MONTHLY_CURRENCY

        total_cents = 0
        currency = PREMIUM_MONTHLY_CURRENCY
        items = stripe_list_data(stripe_get(subscription, "items", {}))
        for item in items:
            price = stripe_get(item, "price") or stripe_get(item, "plan") or {}
            unit_amount = stripe_get(price, "unit_amount")
            unit_amount_decimal = stripe_get(price, "unit_amount_decimal")
            if unit_amount is None and unit_amount_decimal is not None:
                try:
                    unit_amount = int(float(unit_amount_decimal))
                except (TypeError, ValueError):
                    unit_amount = 0
            unit_amount = int(unit_amount or 0)
            quantity = int(stripe_get(item, "quantity", 1) or 1)
            recurring = stripe_get(price, "recurring") or {}
            interval = stripe_get(recurring, "interval") or stripe_get(price, "interval") or "month"
            interval_count = int(stripe_get(recurring, "interval_count") or stripe_get(price, "interval_count") or 1)
            if stripe_get(price, "currency"):
                currency = stripe_get(price, "currency")

            monthly_cents = unit_amount * quantity
            if interval == "year":
                monthly_cents = round(monthly_cents / (12 * max(interval_count, 1)))
            elif interval == "week":
                monthly_cents = round(monthly_cents * 52 / (12 * max(interval_count, 1)))
            elif interval == "day":
                monthly_cents = round(monthly_cents * 365 / (12 * max(interval_count, 1)))
            elif interval == "month":
                monthly_cents = round(monthly_cents / max(interval_count, 1))

            total_cents += monthly_cents

        discount = stripe_get(subscription, "discount")
        coupon = stripe_get(discount, "coupon", {}) if discount else {}
        if total_cents and coupon:
            if stripe_get(coupon, "percent_off") is not None:
                total_cents = round(total_cents * (1 - float(stripe_get(coupon, "percent_off") or 0) / 100))
            elif stripe_get(coupon, "amount_off") is not None and (stripe_get(coupon, "currency") or currency) == currency:
                total_cents = max(0, total_cents - int(stripe_get(coupon, "amount_off") or 0))

        return max(0, total_cents), currency
    except Exception:
        logging.exception("Unable to calculate Stripe subscription revenue")
        return 0, PREMIUM_MONTHLY_CURRENCY


async def retrieve_subscription_monthly_revenue(subscription_id: str = "") -> tuple[int, str]:
    if not STRIPE_SECRET_KEY or not subscription_id:
        return 0, PREMIUM_MONTHLY_CURRENCY
    cached = STRIPE_SUBSCRIPTION_REVENUE_CACHE.get(subscription_id)
    if cached and cached["expires_at"] > time.time():
        return cached["cents"], cached["currency"]
    try:
        subscription = stripe.Subscription.retrieve(subscription_id, expand=["items.data.price"])
        cents, currency = subscription_monthly_revenue_cents(subscription)
        STRIPE_SUBSCRIPTION_REVENUE_CACHE[subscription_id] = {
            "expires_at": time.time() + STRIPE_REVENUE_CACHE_SECONDS,
            "cents": cents,
            "currency": currency,
        }
        return cents, currency
    except Exception:
        logging.exception("Unable to retrieve Stripe subscription %s for revenue stats", subscription_id)
        return 0, PREMIUM_MONTHLY_CURRENCY


async def retrieve_stats_subscription_for_user(user: dict) -> Optional[object]:
    if not STRIPE_SECRET_KEY:
        return None
    cache_key = user.get("stripe_subscription_id") or user.get("stripe_customer_id") or user.get("email") or user.get("id")
    if cache_key:
        cached = STRIPE_USER_SUBSCRIPTION_STATS_CACHE.get(cache_key)
        if cached and cached["expires_at"] > time.time():
            return cached["subscription"]

    subscription = None
    subscription_id = user.get("stripe_subscription_id", "")
    customer_id = user.get("stripe_customer_id", "")
    try:
        if subscription_id:
            candidate = stripe.Subscription.retrieve(subscription_id, expand=["items.data.price"])
            if subscription_grants_premium(candidate):
                subscription = candidate

        customer_ids = []
        if customer_id:
            customer_ids.append(customer_id)
        if not subscription and user.get("email"):
            escaped_email = user["email"].replace("'", "\\'")
            customers = stripe.Customer.search(query=f"email:'{escaped_email}'", limit=5)
            customer_ids.extend([stripe_get(customer, "id") for customer in customers.data if stripe_get(customer, "id") not in customer_ids])

        for candidate_customer_id in customer_ids:
            if subscription:
                break
            subscriptions = stripe.Subscription.list(customer=candidate_customer_id, status="all", limit=20, expand=["data.items.data.price"])
            subscription = next((item for item in subscriptions.data if subscription_grants_premium(item)), None)

        if cache_key:
            STRIPE_USER_SUBSCRIPTION_STATS_CACHE[cache_key] = {
                "expires_at": time.time() + STRIPE_REVENUE_CACHE_SECONDS,
                "subscription": subscription,
            }
        return subscription
    except Exception:
        logging.exception("Unable to retrieve Stripe subscription for premium stats user %s", user.get("id") or user.get("email"))
        return None


def stripe_customer_email(subscription: object) -> str:
    customer = stripe_get(subscription, "customer") if subscription else None
    return (stripe_get(customer, "email", "") or "").strip().lower()


def subscription_counts_as_current_stripe_premium(subscription: Optional[object]) -> bool:
    if not subscription:
        return False
    if stripe_get(subscription, "cancel_at_period_end"):
        return False
    return stripe_active_status(stripe_get(subscription, "status", ""))


async def direct_stripe_premium_stats() -> dict:
    if not STRIPE_SECRET_KEY:
        return {
            "active": 0,
            "trialing": 0,
            "monthly_revenue_cents": 0,
            "currency": PREMIUM_MONTHLY_CURRENCY,
            "emails": set(),
            "stripe_configured": False,
            "stripe_checked": False,
            "stripe_error": "Stripe secret key is not configured",
        }
    cached = STRIPE_DIRECT_SUBSCRIPTION_STATS_CACHE.get("stats")
    if cached and STRIPE_DIRECT_SUBSCRIPTION_STATS_CACHE.get("expires_at", 0) > time.time():
        return cached

    stats = {
        "active": 0,
        "trialing": 0,
        "monthly_revenue_cents": 0,
        "currency": PREMIUM_MONTHLY_CURRENCY,
        "emails": set(),
        "stripe_configured": True,
        "stripe_checked": True,
        "stripe_error": "",
    }
    try:
        for wanted_status in ("active", "trialing"):
            response = stripe.Subscription.list(
                status=wanted_status,
                limit=100,
                expand=["data.customer", "data.items.data.price"],
            )
            subscriptions = response.auto_paging_iter() if hasattr(response, "auto_paging_iter") else response.data
            for subscription in subscriptions:
                if stripe_get(subscription, "cancel_at_period_end"):
                    continue
                customer_email = stripe_customer_email(subscription)
                if customer_email and email_excluded_from_premium_stats(customer_email):
                    continue
                if customer_email:
                    stats["emails"].add(customer_email)

                if wanted_status == "active":
                    stats["active"] += 1
                    revenue_cents, revenue_currency = subscription_monthly_revenue_cents(subscription)
                    stats["monthly_revenue_cents"] += revenue_cents
                    if revenue_cents:
                        stats["currency"] = revenue_currency
                else:
                    stats["trialing"] += 1

        STRIPE_DIRECT_SUBSCRIPTION_STATS_CACHE["stats"] = stats
        STRIPE_DIRECT_SUBSCRIPTION_STATS_CACHE["expires_at"] = time.time() + STRIPE_REVENUE_CACHE_SECONDS
        return stats
    except Exception as exc:
        stats["stripe_error"] = str(exc)[:240]
        logging.exception("Unable to retrieve direct Stripe premium stats")
        return stats


def user_is_staff(user: Optional[dict]) -> bool:
    return bool(user and user.get("role") in {"Admin", "Uploader"})


def user_is_temp_mod(user: Optional[dict]) -> bool:
    return bool(user and user.get("role") == "Temp Mod")


def user_can_upload(user: Optional[dict]) -> bool:
    return user_is_staff(user) or user_is_temp_mod(user)


def user_has_premium_flags(user: Optional[dict]) -> bool:
    if not user:
        return False
    return bool(
        stripe_active_status(user.get("premium_status", ""))
        or user.get("premium_cancel_at_period_end")
        or user.get("premium_cancelled")
        or user.get("stripe_subscription_id")
    )


async def clear_premium_access(user: dict) -> dict:
    updates = {
        "premium_status": "inactive",
        "premium_cancel_at_period_end": False,
        "premium_cancelled": False,
        "stripe_subscription_id": "",
        "updated_at": now_iso(),
    }
    await db.users.update_one({"id": user["id"]}, {"$set": updates})
    return {**user, **updates}


async def sync_user_from_stripe(user: dict) -> dict:
    if not user.get("id"):
        return user
    if email_has_manual_premium(user.get("email", "")):
        updates = {
            "premium_status": "active",
            "premium_cancel_at_period_end": False,
            "premium_cancelled": False,
            "updated_at": now_iso(),
        }
        await db.users.update_one({"id": user["id"]}, {"$set": updates})
        return {**user, **updates, "manual_premium": True}
    if not STRIPE_SECRET_KEY:
        return user
    try:
        customer_id = user.get("stripe_customer_id", "")
        subscription_id = user.get("stripe_subscription_id", "")
        candidate_customers = []
        direct_subscription = None
        subscription_missing = False

        if subscription_id:
            try:
                direct_subscription = stripe.Subscription.retrieve(subscription_id)
                if not customer_id and stripe_get(direct_subscription, "customer"):
                    customer_id = stripe_get(direct_subscription, "customer")
            except stripe.error.InvalidRequestError:
                subscription_missing = True
                logging.warning("Stored Stripe subscription %s could not be retrieved", subscription_id)

        if customer_id:
            try:
                candidate_customers.append(stripe.Customer.retrieve(customer_id))
            except stripe.error.StripeError:
                logging.warning("Stored Stripe customer %s could not be retrieved", customer_id)

        if not candidate_customers:
            escaped_user_id = user["id"].replace("'", "\\'")
            customers = stripe.Customer.search(
                query=f"metadata['user_id']:'{escaped_user_id}'",
                limit=5,
            )
            candidate_customers.extend(customers.data)

        if not candidate_customers and user.get("email"):
            escaped_email = user["email"].replace("'", "\\'")
            customers = stripe.Customer.search(
                query=f"email:'{escaped_email}'",
                limit=5,
            )
            candidate_customers.extend(customers.data)

        if not candidate_customers and not direct_subscription:
            if not user_is_staff(user) and (subscription_missing or user_has_premium_flags(user)):
                return await clear_premium_access(user)
            return user

        fallback_customer = candidate_customers[0] if candidate_customers else None
        fallback_subscription = direct_subscription
        active_customer = None
        active_subscription = None

        if not direct_subscription:
            for customer in candidate_customers:
                subscriptions = stripe.Subscription.list(customer=stripe_get(customer, "id"), status="all", limit=20)
                if fallback_subscription is None and subscriptions.data:
                    fallback_subscription = subscriptions.data[0]
                matching_subscription = next(
                    (item for item in subscriptions.data if subscription_grants_premium(item)),
                    None,
                )
                if matching_subscription:
                    active_customer = customer
                    active_subscription = matching_subscription
                    break

        selected_customer = active_customer or fallback_customer
        selected_subscription = active_subscription or fallback_subscription
        grants_premium = subscription_grants_premium(selected_subscription)
        premium_cancelled = subscription_is_cancelled(selected_subscription)
        updates = {
            "stripe_customer_id": stripe_get(selected_customer, "id") if selected_customer else (stripe_get(selected_subscription, "customer", "") if selected_subscription else ""),
            "premium_status": stripe_get(selected_subscription, "status") if grants_premium else "inactive",
            "premium_cancel_at_period_end": bool(stripe_get(selected_subscription, "cancel_at_period_end")) if selected_subscription else False,
            "premium_cancelled": premium_cancelled,
            "stripe_subscription_id": stripe_get(selected_subscription, "id") if selected_subscription else "",
            "updated_at": now_iso(),
        }
        await db.users.update_one({"id": user["id"]}, {"$set": updates})
        return {**user, **updates}
    except stripe.error.StripeError:
        logging.exception("Unable to reconcile Stripe customer for %s", user.get("id"))
        if not user_is_staff(user) and user_has_premium_flags(user):
            return await clear_premium_access(user)
        return user
    except Exception:
        logging.exception("Unexpected Stripe reconciliation failure for %s", user.get("id"))
        if not user_is_staff(user) and user_has_premium_flags(user):
            return await clear_premium_access(user)
        return user


async def user_filter_for_stripe_event(obj: dict) -> Optional[dict]:
    metadata = stripe_get(obj, "metadata", {}) or {}
    user_id = stripe_get(metadata, "user_id") or stripe_get(obj, "client_reference_id")
    if user_id:
        return {"id": user_id}
    customer_id = stripe_get(obj, "customer")
    if customer_id:
        existing = await db.users.find_one({"stripe_customer_id": customer_id}, {"_id": 0, "id": 1})
        if existing:
            return {"id": existing["id"]}
    return None


def twitch_request_headers(access_token: str) -> dict:
    return {
        "Client-ID": TWITCH_CLIENT_ID,
        "Authorization": f"Bearer {access_token}",
    }


def twitch_exchange_code(code: str) -> dict:
    response = requests.post(
        "https://id.twitch.tv/oauth2/token",
        data={
            "client_id": TWITCH_CLIENT_ID,
            "client_secret": TWITCH_CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": twitch_redirect_uri(),
        },
        timeout=12,
    )
    response.raise_for_status()
    return response.json()


def twitch_get_app_access_token() -> str:
    response = requests.post(
        "https://id.twitch.tv/oauth2/token",
        data={
            "client_id": TWITCH_CLIENT_ID,
            "client_secret": TWITCH_CLIENT_SECRET,
            "grant_type": "client_credentials",
        },
        timeout=12,
    )
    response.raise_for_status()
    return response.json().get("access_token", "")


def twitch_resolve_broadcaster_id() -> str:
    if TWITCH_BROADCASTER_ID:
        return TWITCH_BROADCASTER_ID
    app_token = twitch_get_app_access_token()
    response = requests.get(
        "https://api.twitch.tv/helix/users",
        params={"login": TWITCH_BROADCASTER_LOGIN},
        headers=twitch_request_headers(app_token),
        timeout=12,
    )
    response.raise_for_status()
    users = response.json().get("data", [])
    return users[0]["id"] if users else ""


def twitch_user_from_token(access_token: str) -> dict:
    response = requests.get(
        "https://api.twitch.tv/helix/users",
        headers=twitch_request_headers(access_token),
        timeout=12,
    )
    response.raise_for_status()
    users = response.json().get("data", [])
    if not users:
        raise HTTPException(status_code=400, detail="Could not read Twitch user")
    return users[0]


def twitch_check_user_subscription(access_token: str, twitch_user_id: str) -> bool:
    broadcaster_id = twitch_resolve_broadcaster_id()
    if not broadcaster_id:
        raise HTTPException(status_code=503, detail="Twitch broadcaster account was not found")
    response = requests.get(
        "https://api.twitch.tv/helix/subscriptions/user",
        params={"broadcaster_id": broadcaster_id, "user_id": twitch_user_id},
        headers=twitch_request_headers(access_token),
        timeout=12,
    )
    if response.status_code == 404:
        return False
    response.raise_for_status()
    return bool(response.json().get("data"))


async def request_user(request: Request, required: bool = False) -> Optional[dict]:
    authorization = request.headers.get("authorization", "")
    token = ""
    if authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    if not token:
        token = request.query_params.get("access_token", "")
    if not token:
        if required:
            raise HTTPException(status_code=401, detail="Sign in required")
        return None
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        if required:
            raise HTTPException(status_code=401, detail="Invalid or expired session")
        return None
    user = await db.users.find_one({"id": payload.get("sub")}, {"_id": 0})
    if not user and required:
        raise HTTPException(status_code=401, detail="User not found")
    return user


def has_premium_access(user: Optional[dict]) -> bool:
    if not user:
        return False
    if user_is_staff(user):
        return True
    if email_has_manual_premium(user.get("email", "")):
        return True
    return stripe_active_status(user.get("premium_status", ""))


def has_accepted_premium_terms(user: Optional[dict]) -> bool:
    return bool(user and user.get("premium_terms_accepted_version") == PREMIUM_TERMS_VERSION)


def premium_terms_required(user: Optional[dict]) -> bool:
    if not user or not has_premium_access(user) or has_accepted_premium_terms(user):
        return False
    email = (user.get("email") or "").strip().lower()
    return not user_is_staff(user) or email in PREMIUM_TERMS_PREVIEW_EMAILS


def require_premium_terms(user: Optional[dict]) -> None:
    if premium_terms_required(user):
        raise HTTPException(
            status_code=428,
            detail="Accept the Premium Asset Licence before accessing Premium assets",
        )


def has_cancelled_premium(user: Optional[dict]) -> bool:
    return bool(user and user.get("premium_cancelled") and not user_is_staff(user))


def can_manage_assets(user: Optional[dict]) -> bool:
    return user_is_staff(user)


def can_upload_assets(user: Optional[dict]) -> bool:
    return user_can_upload(user)


def ai_generation_limit(user: dict) -> Optional[int]:
    if user_is_staff(user):
        return None
    if has_premium_access(user):
        return 30
    return 5


def ai_image_settings_for_user(user: dict) -> dict:
    premium_tier = has_premium_access(user)
    model = FAL_IMAGE_PREMIUM_MODEL if premium_tier else FAL_IMAGE_FREE_MODEL
    return {
        "provider": "fal",
        "model": model,
        "resolution": FAL_IMAGE_PREMIUM_RESOLUTION if "nano-banana-pro" in model else "",
        "tier": "premium" if premium_tier else "free",
    }


def ai_usage_date() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


async def ai_usage_for_user(user: dict) -> dict:
    usage_date = ai_usage_date()
    base_limit = ai_generation_limit(user)
    record_id = f"{user['id']}:{usage_date}"
    record = await db.ai_image_usage.find_one({"id": record_id}, {"_id": 0}) or {}
    used = int(record.get("used", 0))
    unlimited = base_limit is None
    limit = None if unlimited else base_limit
    image_settings = ai_image_settings_for_user(user)
    remaining = None if unlimited else max(limit - used, 0)
    return {
        "date": usage_date,
        "period": usage_date,
        "used": used,
        "limit": limit,
        "base_limit": base_limit,
        "remaining": remaining,
        "unlimited": unlimited,
        "image_provider": image_settings["provider"],
        "image_model": image_settings["model"],
        "image_tier": image_settings["tier"],
    }


def prepare_fal_image_upload(image_bytes: bytes, content_type: str, filename: str) -> tuple[str, bytes, str]:
    """Resize and lightly compress uploaded images before Fal image edits.

    Fal accepts image URLs, including data URLs. Keeping uploads to a sane max
    dimension makes queue submissions faster and cheaper to process.
    """
    try:
        image = Image.open(io.BytesIO(image_bytes))
        image = ImageOps.exif_transpose(image)
    except UnidentifiedImageError:
        return (Path(filename or "image.png").name, image_bytes, content_type)

    if image.width > FAL_IMAGE_MAX_DIMENSION or image.height > FAL_IMAGE_MAX_DIMENSION:
        image.thumbnail((FAL_IMAGE_MAX_DIMENSION, FAL_IMAGE_MAX_DIMENSION), Image.Resampling.LANCZOS)

    has_alpha = image.mode in {"RGBA", "LA"} or ("transparency" in image.info)
    output = io.BytesIO()
    safe_stem = Path(filename or "image").stem or "image"
    if has_alpha:
        image = image.convert("RGBA")
        image.save(output, format="PNG", optimize=True)
        return (f"{safe_stem}.png", output.getvalue(), "image/png")

    image = image.convert("RGB")
    jpeg_quality = max(50, min(FAL_IMAGE_JPEG_QUALITY, 95))
    image.save(output, format="JPEG", quality=jpeg_quality, optimize=True, progressive=True)
    return (f"{safe_stem}.jpg", output.getvalue(), "image/jpeg")


def fal_error_message(payload, fallback: str = "Fal image edit failed") -> str:
    if isinstance(payload, dict):
        detail = payload.get("detail") or payload.get("error") or payload.get("message")
        if isinstance(detail, str):
            return detail
        if isinstance(detail, dict):
            return detail.get("message") or detail.get("detail") or fallback
        if isinstance(detail, list) and detail:
            first = detail[0]
            if isinstance(first, str):
                return first
            if isinstance(first, dict):
                return first.get("msg") or first.get("message") or fallback
    return fallback


def extract_fal_image_data(payload) -> tuple[str, str]:
    images = payload.get("images") or []
    if not images or not isinstance(images[0], dict):
        raise HTTPException(status_code=502, detail="Fal did not return an edited image")

    image_result = images[0]
    image_url = image_result.get("url", "")
    content_type = image_result.get("content_type") or f"image/{FAL_IMAGE_OUTPUT_FORMAT}"
    if image_url.startswith("data:"):
        header, encoded = image_url.split(",", 1)
        mime_match = re.match(r"data:([^;]+);base64", header)
        return encoded, mime_match.group(1) if mime_match else content_type
    if image_url.startswith(("http://", "https://")):
        response = requests.get(image_url, timeout=90)
        if response.status_code >= 400:
            raise HTTPException(status_code=502, detail="Fal returned an image URL that could not be downloaded")
        return base64.b64encode(response.content).decode("utf-8"), response.headers.get("content-type", content_type)

    raise HTTPException(status_code=502, detail="Fal did not return a usable image URL")


def base64_size_bytes(encoded: str) -> int:
    clean = re.sub(r"\s+", "", encoded or "")
    if not clean:
        return 0
    padding = len(clean) - len(clean.rstrip("="))
    return max(0, (len(clean) * 3) // 4 - padding)


async def require_uploader(request: Request) -> dict:
    user = await request_user(request)
    if user and can_upload_assets(user):
        return user
    # The password compatibility path exists only for the local mock preview.
    if USE_MOCK_DB and request.headers.get("x-upload-password") in LOCAL_PREVIEW_UPLOAD_PASSWORDS:
        return {"id": "local:uploader", "role": "Uploader"}
    raise HTTPException(status_code=403, detail="Upload access required")


async def require_delete_access(request: Request) -> dict:
    user = await request_user(request, required=True)
    if can_manage_assets(user):
        return user
    raise HTTPException(status_code=403, detail="Admin or full uploader account required")


async def require_admin(request: Request) -> dict:
    user = await request_user(request, required=True)
    if user.get("role") != "Admin":
        raise HTTPException(status_code=403, detail="Admin account required")
    return user


def dmca_email_configured() -> bool:
    return bool(SMTP_HOST and SMTP_FROM_EMAIL and DMCA_TO_EMAIL)


def _deliver_email(message: EmailMessage) -> None:
    context = ssl.create_default_context()
    if SMTP_USE_SSL:
        client = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=20, context=context)
    else:
        client = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20)
    with client:
        client.ehlo()
        if SMTP_USE_TLS and not SMTP_USE_SSL:
            client.starttls(context=context)
            client.ehlo()
        if SMTP_USERNAME and SMTP_PASSWORD:
            client.login(SMTP_USERNAME, SMTP_PASSWORD)
        client.send_message(message)


def _send_dmca_email(submission: "ContactSubmission") -> None:
    subject_asset = re.sub(r"[\r\n]+", " ", submission.content_or_subject).strip()[:120]
    message = EmailMessage()
    message["Subject"] = f"DMCA removal request: {subject_asset}"
    message["From"] = SMTP_FROM_EMAIL
    message["To"] = DMCA_TO_EMAIL
    message["Reply-To"] = submission.email
    message.set_content(
        "A new DMCA removal request was submitted to Effects Academy.\n\n"
        f"Submission ID: {submission.id}\n"
        f"Submitted: {submission.created_at}\n"
        f"Claimant: {submission.full_name}\n"
        f"Claimant email: {submission.email}\n"
        f"Content URL / asset: {submission.content_or_subject}\n\n"
        "Description of the claimed infringement:\n"
        f"{submission.description}\n"
    )
    _deliver_email(message)


def _send_suggestion_email(submission: "ContactSubmission") -> None:
    subject = re.sub(r"[\r\n]+", " ", submission.content_or_subject).strip()[:120]
    message = EmailMessage()
    message["Subject"] = f"Effects Academy suggestion: {subject}"
    message["From"] = SMTP_FROM_EMAIL
    message["To"] = DMCA_TO_EMAIL
    message.set_content(
        "A new anonymous suggestion was submitted to Effects Academy.\n\n"
        f"Submission ID: {submission.id}\n"
        f"Submitted: {submission.created_at}\n"
        f"Subject: {submission.content_or_subject}\n\n"
        "Suggestion:\n"
        f"{submission.description}\n"
    )
    _deliver_email(message)


async def require_asset_access(request: Request, asset: dict):
    if asset.get("category") != "Premium":
        return
    user = await request_user(request)
    if user and user.get("role") in {"Admin", "Uploader"}:
        return
    if user:
        user = await sync_user_from_stripe(user)
    uploader_password = request.headers.get("x-upload-password") or request.query_params.get("upload_password", "")
    if USE_MOCK_DB and uploader_password in LOCAL_PREVIEW_UPLOAD_PASSWORDS:
        return
    if not has_premium_access(user):
        raise HTTPException(status_code=402, detail="Premium subscription required")
    require_premium_terms(user)


def is_premium_video(asset: Optional[dict]) -> bool:
    return bool(asset and asset.get("category") == "Premium" and asset.get("is_video"))


async def require_upload_file_access(request: Request, asset: Optional[dict]):
    """Raw file access. Premium videos are watch-only, so their file is only
    reachable through the stream endpoint, except for staff who manage assets."""
    if not asset:
        return
    await require_asset_access(request, asset)
    if is_premium_video(asset):
        user = await request_user(request)
        if not can_manage_assets(user):
            raise HTTPException(status_code=403, detail="Premium videos can only be watched on the site")


# ---------- Models ----------
class Asset(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: Optional[str] = ""
    category: str  # Torrents | Project Files | Overlays | Audios | Sound FX | Presets | Videos | Premium
    creator_tag: Optional[str] = ""           # for Audios creator (MRBIT, IUSETHIS, ...) or any uploader name
    ae_version: Optional[str] = ""            # for Project Files
    bpm: Optional[str] = ""                   # for Audios
    genre: Optional[str] = ""                 # for Torrents/Audios
    show_group: Optional[str] = ""            # individual show name (The Boys, Dexter, ...)
    torrent_type: Optional[str] = ""          # "Show" | "Movie" for Torrents category
    thumbnail_url: Optional[str] = ""
    file_url: Optional[str] = ""              # internal /api/uploads/...
    original_filename: Optional[str] = ""     # original name to use when downloading
    external_url: Optional[str] = ""          # Drive/Mega/MediaFire link
    pack_id: Optional[str] = ""
    custom_category_id: Optional[str] = ""
    is_updated: bool = False
    updated_at: Optional[str] = ""
    download_count: int = 0
    view_count: int = 0
    has_external_url: Optional[bool] = False
    is_video: bool = False                    # Premium watch-only video (streamed, never downloadable)
    video_source: Optional[str] = ""          # upload | drive | youtube
    video_status: Optional[str] = ""          # importing | ready | failed
    video_error: Optional[str] = ""
    video_height: int = 0                     # short side of the original, e.g. 1080
    video_renditions: List[dict] = Field(default_factory=list)  # [{"height": 720, "file_url": "/api/uploads/..."}]
    video_renditions_status: Optional[str] = ""  # pending | processing | done | failed | unavailable
    video_rev: Optional[str] = ""             # changes on every source edit; stale jobs stop writing
    created_at: str = Field(default_factory=now_iso)


class AssetCreate(BaseModel):
    title: str
    description: Optional[str] = ""
    category: str
    creator_tag: Optional[str] = ""
    ae_version: Optional[str] = ""
    bpm: Optional[str] = ""
    genre: Optional[str] = ""
    show_group: Optional[str] = ""
    torrent_type: Optional[str] = ""
    thumbnail_url: Optional[str] = ""
    file_url: Optional[str] = ""
    original_filename: Optional[str] = ""
    external_url: Optional[str] = ""
    pack_id: Optional[str] = ""
    custom_category_id: Optional[str] = ""
    is_updated: Optional[bool] = False
    updated_at: Optional[str] = ""
    is_video: Optional[bool] = False


class AssetUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    creator_tag: Optional[str] = None
    ae_version: Optional[str] = None
    bpm: Optional[str] = None
    genre: Optional[str] = None
    show_group: Optional[str] = None
    torrent_type: Optional[str] = None
    thumbnail_url: Optional[str] = None
    file_url: Optional[str] = None
    original_filename: Optional[str] = None
    external_url: Optional[str] = None
    pack_id: Optional[str] = None
    custom_category_id: Optional[str] = None
    is_updated: Optional[bool] = None
    updated_at: Optional[str] = None
    is_video: Optional[bool] = None


class Pack(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    category: str
    description: Optional[str] = ""
    thumbnail_url: Optional[str] = ""
    created_at: str = Field(default_factory=now_iso)


class PackCreate(BaseModel):
    name: str
    category: str
    description: Optional[str] = ""
    thumbnail_url: Optional[str] = ""


class CustomCategory(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    color: str = "#00F0FF"
    thumbnail_url: Optional[str] = ""
    parent_category: Optional[str] = ""
    created_at: str = Field(default_factory=now_iso)


class CustomCategoryCreate(BaseModel):
    name: str
    color: str = "#00F0FF"
    thumbnail_url: Optional[str] = ""
    parent_category: Optional[str] = ""


class ContactSubmission(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    kind: str  # dmca | suggestion
    full_name: str
    email: str
    content_or_subject: str
    description: str
    created_at: str = Field(default_factory=now_iso)


class ContactCreate(BaseModel):
    full_name: str
    email: EmailStr
    content_or_subject: str
    description: str


class SuggestionCreate(BaseModel):
    content_or_subject: str
    description: str


class PremiumDownloadLink(BaseModel):
    url: str
    token: str
    expires_at: int
    expires_in_seconds: int


class CategoryOverride(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    kind: str  # "show" | "creator"
    name: str
    image_url: Optional[str] = ""
    color_from: Optional[str] = ""
    color_to: Optional[str] = ""
    accent: Optional[str] = ""
    text_color: Optional[str] = ""
    blur_px: Optional[float] = None  # null = use default; 0 = sharp; >0 = blurred
    deleted: bool = False
    # Creators only: where their name links to across the site (TikTok, YouTube, ...)
    credit_url: Optional[str] = ""
    updated_at: str = Field(default_factory=now_iso)


class CategoryOverrideUpsert(BaseModel):
    new_name: Optional[str] = None
    image_url: Optional[str] = None
    color_from: Optional[str] = None
    color_to: Optional[str] = None
    accent: Optional[str] = None
    text_color: Optional[str] = None
    blur_px: Optional[float] = None
    deleted: Optional[bool] = None


class CreatorCreditUpdate(BaseModel):
    credit_url: str = ""


def creator_key(name: Optional[str]) -> str:
    """One key per creator, so "MrBit" and "MRBIT AUDIOS" are the same person.

    Case, spacing and punctuation are ignored, and a trailing "audio(s)" is dropped
    unless that would leave almost nothing (so "Studios" stays "studios").
    """
    text = re.sub(r"[^a-z0-9]+", "", (name or "").lower())
    match = re.match(r"^(.*?)(?:audios|audio)$", text)
    if match and len(match.group(1)) >= 3:
        text = match.group(1)
    return text


def normalize_credit_url(value: Optional[str]) -> str:
    """A creator's credit link: http(s) only, 'https://' added when it's missing. Empty clears it."""
    text = (value or "").strip()
    if not text:
        return ""
    if len(text) > 500:
        raise HTTPException(status_code=400, detail="Credit link must be 500 characters or less")
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", text):
        text = "https://" + text
    parts = urlsplit(text)
    if parts.scheme not in ("http", "https") or not parts.netloc or "." not in parts.netloc:
        raise HTTPException(status_code=400, detail="Enter a full link, like https://www.tiktok.com/@name")
    return text


class PasswordCheck(BaseModel):
    password: str


class GoogleCredential(BaseModel):
    credential: str


class DevLoginRequest(BaseModel):
    premium: bool = False


class CheckoutConfirmation(BaseModel):
    session_id: str


class ExtensionPairingCodeRedeem(BaseModel):
    code: str
    device_id: str


class RoleUpdate(BaseModel):
    role: str


class PremiumPromotionCreate(BaseModel):
    name: Optional[str] = "Premium promotion"
    percent_off: int
    starts_at: str
    ends_at: str
    duration: Optional[str] = "once"  # once | forever
    enabled: Optional[bool] = True


class SetupPageSettings(BaseModel):
    title: str = "PRODUCTS I USE"
    intro: str = "People always ask me what gear I use, so I put everything in one place. Some links may be affiliate links."
    background_url: Optional[str] = "/media/mrbit-setup-default-bg.png"
    background_color: str = "#5F438C"
    item_background: str = "rgba(38, 38, 42, 0.82)"
    accent_color: str = "#A78BFA"
    updated_at: str = Field(default_factory=now_iso)


class SetupPageSettingsUpdate(BaseModel):
    title: Optional[str] = None
    intro: Optional[str] = None
    background_url: Optional[str] = None
    background_color: Optional[str] = None
    item_background: Optional[str] = None
    accent_color: Optional[str] = None


class SetupCategory(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: Optional[str] = ""
    image_url: Optional[str] = ""
    image_scale: Optional[float] = 1.0
    is_software: bool = False
    background: Optional[str] = ""
    sort_order: int = 0
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)


class SetupCategoryCreate(BaseModel):
    name: str
    description: Optional[str] = ""
    image_url: Optional[str] = ""
    image_scale: Optional[float] = 1.0
    is_software: Optional[bool] = False
    background: Optional[str] = ""
    sort_order: Optional[int] = 0


class SetupCategoryUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    image_scale: Optional[float] = None
    is_software: Optional[bool] = None
    background: Optional[str] = None
    sort_order: Optional[int] = None


class SetupItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    category_id: str
    name: str
    description: Optional[str] = ""
    image_url: Optional[str] = ""
    image_scale: Optional[float] = 1.0
    amazon_url: str
    price: Optional[str] = ""
    price_note: Optional[str] = ""
    background: Optional[str] = ""
    sort_order: int = 0
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)


class SetupItemCreate(BaseModel):
    category_id: str
    name: str
    description: Optional[str] = ""
    image_url: Optional[str] = ""
    image_scale: Optional[float] = 1.0
    amazon_url: str
    price: Optional[str] = ""
    price_note: Optional[str] = ""
    background: Optional[str] = ""
    sort_order: Optional[int] = 0


class SetupItemUpdate(BaseModel):
    category_id: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    image_scale: Optional[float] = None
    amazon_url: Optional[str] = None
    price: Optional[str] = None
    price_note: Optional[str] = None
    background: Optional[str] = None
    sort_order: Optional[int] = None


class AnalyticsVisit(BaseModel):
    visitor_id: str
    path: Optional[str] = "/"
    heartbeat: bool = False


class AiImageEditResponse(BaseModel):
    image_base64: str
    mime_type: str = "image/png"
    used: int
    limit: Optional[int] = None
    base_limit: Optional[int] = None
    remaining: Optional[int] = None
    unlimited: bool = False
    period: Optional[str] = None
    image_provider: Optional[str] = None
    image_model: Optional[str] = None
    image_tier: Optional[str] = None
    storage_saved: Optional[bool] = False
    storage_item_id: Optional[str] = None


class AiImageStorageItem(BaseModel):
    id: str
    image_base64: str
    mime_type: str = "image/png"
    replacement_text: str
    style_notes: Optional[str] = ""
    image_provider: Optional[str] = None
    image_model: Optional[str] = None
    image_tier: Optional[str] = None
    size_bytes: int = 0
    created_at: str


class AiImageStorageResponse(BaseModel):
    available: bool
    total_bytes: int = 0
    count: int = 0
    items: List[AiImageStorageItem] = []


# ---------- Routes ----------
@api_router.get("/")
async def root():
    return {"message": "Effects Academy API", "status": "ok"}


@api_router.post("/auth/verify-password")
async def verify_password(payload: PasswordCheck):
    return {"valid": bool(USE_MOCK_DB and payload.password in LOCAL_PREVIEW_UPLOAD_PASSWORDS)}


@api_router.get("/auth/config")
async def auth_config():
    promotion = await active_premium_promotion()
    return {
        "google_client_id": GOOGLE_CLIENT_ID,
        "google_login_uri": GOOGLE_LOGIN_URI,
        "stripe_configured": bool(STRIPE_SECRET_KEY),
        "twitch_configured": twitch_configured(),
        "twitch_broadcaster_login": TWITCH_BROADCASTER_LOGIN,
        "twitch_discount_percent": TWITCH_DISCOUNT_PERCENT,
        "stripe_twitch_coupon_configured": bool(STRIPE_TWITCH_COUPON_ID),
        "active_premium_promotion": public_premium_promotion(promotion),
        "dev_login_enabled": USE_MOCK_DB,
        "object_storage_configured": USE_OBJECT_STORAGE,
        "ai_image_configured": bool(FAL_KEY),
        "fal_image_configured": bool(FAL_KEY),
        "fal_image_free_model": FAL_IMAGE_FREE_MODEL,
        "fal_image_premium_model": FAL_IMAGE_PREMIUM_MODEL,
        "fal_image_output_format": FAL_IMAGE_OUTPUT_FORMAT,
        "fal_image_premium_resolution": FAL_IMAGE_PREMIUM_RESOLUTION,
        "fal_image_max_dimension": FAL_IMAGE_MAX_DIMENSION,
    }


async def authenticate_google_credential(credential: str):
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Google Login is not configured")
    try:
        info = google_id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            GOOGLE_CLIENT_ID,
        )
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid Google credential")
    if not info.get("email_verified"):
        raise HTTPException(status_code=401, detail="Google email is not verified")
    user_id = f"google:{info['sub']}"
    existing = await db.users.find_one({"id": user_id}, {"_id": 0})
    updates = {
        "email": info.get("email", ""),
        "name": info.get("name", ""),
        "picture": info.get("picture", ""),
        "updated_at": now_iso(),
        "role": role_for_email(info.get("email", ""), (existing or {}).get("role", "Viewer")),
    }
    if existing:
        await db.users.update_one({"id": user_id}, {"$set": updates})
    else:
        await db.users.insert_one({
            "id": user_id,
            **updates,
            "role": updates["role"],
            "premium_status": "inactive",
            "created_at": now_iso(),
        })
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    user = await sync_user_from_stripe(user)
    return {"token": create_session_token(user_id), "user": public_user(user)}


@api_router.post("/auth/google")
async def google_login(payload: GoogleCredential):
    return await authenticate_google_credential(payload.credential)


@api_router.post("/auth/google/callback")
async def google_login_callback(
    request: Request,
    credential: str = Form(...),
    g_csrf_token: str = Form(...),
):
    cookie_token = request.cookies.get("g_csrf_token")
    if not cookie_token or cookie_token != g_csrf_token:
        return RedirectResponse(f"{FRONTEND_URL}/login?error=google-csrf", status_code=303)
    try:
        result = await authenticate_google_credential(credential)
    except HTTPException:
        return RedirectResponse(f"{FRONTEND_URL}/login?error=google-signin", status_code=303)
    return RedirectResponse(
        f"{FRONTEND_URL}/auth/google/callback#token={result['token']}",
        status_code=303,
    )


@api_router.post("/auth/dev-login")
async def dev_login(payload: DevLoginRequest):
    if not USE_MOCK_DB:
        raise HTTPException(status_code=404, detail="Not found")
    user_id = "local:viewer"
    record = {
        "id": user_id,
        "email": "viewer@effectsacademy.local",
        "name": "Local Viewer",
        "picture": "",
        "role": "Viewer",
        "premium_status": "active" if payload.premium else "inactive",
        "updated_at": now_iso(),
    }
    await db.users.update_one(
        {"id": user_id},
        {"$set": record, "$setOnInsert": {"created_at": now_iso()}},
        upsert=True,
    )
    return {"token": create_session_token(user_id), "user": public_user(record)}


@api_router.get("/auth/me")
async def auth_me(request: Request):
    user = await request_user(request, required=True)
    user = await sync_user_from_stripe(user)
    return public_user(user)


@api_router.post("/premium/terms/accept")
async def accept_premium_terms(request: Request):
    user = await request_user(request, required=True)
    user = await sync_user_from_stripe(user)
    if not has_premium_access(user):
        raise HTTPException(status_code=402, detail="Active Premium subscription required")

    accepted_at = now_iso()
    updates = {
        "premium_terms_accepted_version": PREMIUM_TERMS_VERSION,
        "premium_terms_accepted_at": accepted_at,
        "updated_at": accepted_at,
    }
    await db.users.update_one({"id": user["id"]}, {"$set": updates})
    return {"ok": True, "user": public_user({**user, **updates})}


@api_router.get("/extension/assets", response_model=List[Asset])
async def list_extension_assets(request: Request):
    user = await request_user(request, required=True)
    user = await sync_user_from_stripe(user)
    if not has_premium_access(user):
        raise HTTPException(status_code=402, detail="Active Premium subscription required to use the After Effects extension")
    require_premium_terms(user)

    device_id = (request.headers.get("x-extension-device-id") or "").strip()
    if len(device_id) < 16 or len(device_id) > 120:
        raise HTTPException(status_code=400, detail="Extension device verification is required")

    linked_device_id = (user.get("extension_device_id") or "").strip()
    if linked_device_id and linked_device_id != device_id:
        raise HTTPException(status_code=403, detail="This Premium account is already linked to another After Effects extension install")

    if not linked_device_id:
        await db.users.update_one(
            {"id": user["id"]},
            {"$set": {
                "extension_device_id": device_id,
                "extension_device_linked_at": now_iso(),
                "updated_at": now_iso(),
            }},
        )

    categories = ["Audios", "Presets", "Project Files", "Premium"]
    docs = await db.assets.find(
        {
            "category": {"$in": categories},
            "file_url": {"$nin": ["", None]},
            "is_video": {"$ne": True},
        },
        {"_id": 0},
    ).sort("created_at", -1).to_list(2000)
    for doc in docs:
        doc["has_external_url"] = bool(doc.get("external_url"))
        if doc.get("category") == "Premium":
            doc["thumbnail_url"] = member_thumbnail_url(doc.get("thumbnail_url") or "")
    return docs


@api_router.post("/extension/pairing-code")
async def create_extension_pairing_code(request: Request):
    user = await request_user(request, required=True)
    user = await sync_user_from_stripe(user)
    if not has_premium_access(user):
        raise HTTPException(status_code=402, detail="Active Premium subscription required")
    require_premium_terms(user)

    code = f"{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
    now_ts = int(time.time())
    await db.extension_pairing_codes.delete_many({
        "$or": [
            {"user_id": user["id"]},
            {"expires_at_ts": {"$lte": now_ts}},
        ]
    })
    await db.extension_pairing_codes.insert_one({
        "code": code,
        "user_id": user["id"],
        "created_at": now_iso(),
        "created_at_ts": now_ts,
        "expires_at_ts": now_ts + 10 * 60,
        "used": False,
    })
    return {"code": code, "expires_in_seconds": 10 * 60}


@api_router.post("/extension/redeem-code")
async def redeem_extension_pairing_code(payload: ExtensionPairingCodeRedeem):
    code = (payload.code or "").strip().upper()
    device_id = (payload.device_id or "").strip()
    if len(device_id) < 16 or len(device_id) > 120:
        raise HTTPException(status_code=400, detail="Extension device verification is required")
    now_ts = int(time.time())
    record = await db.extension_pairing_codes.find_one(
        {
            "code": code,
            "used": {"$ne": True},
            "expires_at_ts": {"$gt": now_ts},
        },
        {"_id": 0},
    )
    if not record:
        raise HTTPException(status_code=400, detail="Pairing code is invalid or expired")

    user = await db.users.find_one({"id": record["user_id"]}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    user = await sync_user_from_stripe(user)
    if not has_premium_access(user):
        raise HTTPException(status_code=402, detail="Active Premium subscription required")
    require_premium_terms(user)

    linked_device_id = (user.get("extension_device_id") or "").strip()
    if linked_device_id and linked_device_id != device_id:
        raise HTTPException(status_code=403, detail="This Premium account is already linked to another After Effects extension install")

    await db.users.update_one(
        {"id": user["id"]},
        {"$set": {
            "extension_device_id": device_id,
            "extension_device_linked_at": now_iso(),
            "updated_at": now_iso(),
        }},
    )
    await db.extension_pairing_codes.update_one(
        {"code": code},
        {"$set": {"used": True, "used_at": now_iso(), "device_id": device_id}},
    )
    return {"token": create_session_token(user["id"]), "user": public_user(user)}


@api_router.post("/extension/reset-device")
async def reset_extension_device(request: Request):
    user = await request_user(request, required=True)
    user = await sync_user_from_stripe(user)
    if not has_premium_access(user):
        raise HTTPException(status_code=402, detail="Active Premium subscription required")
    await db.users.update_one(
        {"id": user["id"]},
        {"$unset": {"extension_device_id": "", "extension_device_linked_at": ""}, "$set": {"updated_at": now_iso()}},
    )
    return {"ok": True}


@api_router.post("/twitch/connect")
async def twitch_connect(request: Request):
    enforce_rate_limit(request, "twitch-connect", limit=20, window_seconds=300)
    user = await request_user(request, required=True)
    if not twitch_configured():
        raise HTTPException(status_code=503, detail="Twitch login is not configured")
    state = secrets.token_urlsafe(32)
    now_ts = int(time.time())
    await db.twitch_oauth_states.insert_one({
        "state": state,
        "user_id": user["id"],
        "created_at": now_iso(),
        "created_at_ts": now_ts,
        "expires_at_ts": now_ts + 10 * 60,
    })
    params = {
        "client_id": TWITCH_CLIENT_ID,
        "redirect_uri": twitch_redirect_uri(),
        "response_type": "code",
        "scope": "user:read:email user:read:subscriptions",
        "state": state,
        "force_verify": "true",
    }
    return {"url": f"https://id.twitch.tv/oauth2/authorize?{urlencode(params)}"}


@api_router.get("/twitch/callback")
async def twitch_callback(code: str = "", state: str = "", error: str = ""):
    if error:
        return RedirectResponse(f"{FRONTEND_URL}/premium?twitch=cancelled", status_code=303)
    if not code or not state:
        return RedirectResponse(f"{FRONTEND_URL}/premium?twitch=error", status_code=303)
    record = await db.twitch_oauth_states.find_one({"state": state}, {"_id": 0})
    await db.twitch_oauth_states.delete_one({"state": state})
    if not record or int(record.get("expires_at_ts") or 0) < int(time.time()):
        return RedirectResponse(f"{FRONTEND_URL}/premium?twitch=expired", status_code=303)
    try:
        token_data = twitch_exchange_code(code)
        access_token = token_data.get("access_token", "")
        twitch_user = twitch_user_from_token(access_token)
        subscribed = twitch_check_user_subscription(access_token, twitch_user["id"])
    except requests.RequestException:
        logging.exception("Twitch OAuth callback failed")
        return RedirectResponse(f"{FRONTEND_URL}/premium?twitch=error", status_code=303)
    except HTTPException:
        logging.exception("Twitch subscription check failed")
        return RedirectResponse(f"{FRONTEND_URL}/premium?twitch=error", status_code=303)

    updates = {
        "twitch_user_id": twitch_user.get("id", ""),
        "twitch_login": twitch_user.get("login", ""),
        "twitch_display_name": twitch_user.get("display_name", ""),
        "twitch_subscribed": subscribed,
        "twitch_subscription_checked_at": now_iso(),
        "twitch_subscription_checked_at_ts": int(time.time()),
        "updated_at": now_iso(),
    }
    await db.users.update_one({"id": record["user_id"]}, {"$set": updates})
    return RedirectResponse(
        f"{FRONTEND_URL}/premium?twitch={'linked' if subscribed else 'not_subscribed'}",
        status_code=303,
    )


@api_router.post("/twitch/refresh-status")
async def twitch_refresh_status(request: Request):
    user = await request_user(request, required=True)
    if not user.get("twitch_user_id"):
        raise HTTPException(status_code=400, detail="No Twitch account is linked")
    return {"user": public_user(user)}


@api_router.post("/twitch/disconnect")
async def twitch_disconnect(request: Request):
    user = await request_user(request, required=True)
    updates = {
        "twitch_user_id": "",
        "twitch_login": "",
        "twitch_display_name": "",
        "twitch_subscribed": False,
        "twitch_subscription_checked_at": "",
        "twitch_subscription_checked_at_ts": 0,
        "updated_at": now_iso(),
    }
    await db.users.update_one({"id": user["id"]}, {"$set": updates})
    return {"user": public_user({**user, **updates})}


@api_router.patch("/admin/users/{user_id}/role")
async def update_user_role(user_id: str, payload: RoleUpdate, request: Request):
    await require_admin(request)
    if payload.role not in {"Viewer", "Temp Mod", "Uploader", "Admin"}:
        raise HTTPException(status_code=400, detail="Role must be Viewer, Temp Mod, Uploader, or Admin")
    result = await db.users.update_one(
        {"id": user_id},
        {"$set": {"role": payload.role, "updated_at": now_iso()}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"ok": True, "role": payload.role}


@api_router.post("/billing/create-checkout-session")
async def create_checkout_session(request: Request):
    enforce_rate_limit(request, "checkout", limit=10, window_seconds=300)
    user = await request_user(request, required=True)
    user = await sync_user_from_stripe(user)
    if has_premium_access(user):
        return {"url": f"{FRONTEND_URL}/premium?already_subscribed=1"}
    twitch_verified = twitch_discount_valid(user)
    has_twitch_discount = twitch_verified and bool(STRIPE_TWITCH_COUPON_ID)
    promotion = await active_premium_promotion()
    promotion_percent = int(promotion.get("percent_off") or 0) if promotion else 0
    automatic_discount = ""
    if promotion and (not has_twitch_discount or promotion_percent >= TWITCH_DISCOUNT_PERCENT):
        automatic_discount = "promotion"
    elif has_twitch_discount:
        automatic_discount = "twitch"
    if twitch_verified and not STRIPE_TWITCH_COUPON_ID and automatic_discount != "promotion":
        raise HTTPException(status_code=503, detail="Twitch discount is verified, but the Stripe Twitch coupon is not configured yet.")
    if not STRIPE_SECRET_KEY:
        if USE_MOCK_DB:
            return {"url": f"{FRONTEND_URL}/premium?checkout=configuration-required", "demo": True}
        raise HTTPException(status_code=503, detail="Stripe is not configured")
    line_item = {"price": STRIPE_PRICE_ID, "quantity": 1} if STRIPE_PRICE_ID else {
        "price_data": {
            "currency": "usd",
            "unit_amount": 599,
            "recurring": {"interval": "month"},
            "product_data": {"name": "Effects Academy Premium"},
        },
        "quantity": 1,
    }
    checkout_params = {
        "mode": "subscription",
        "client_reference_id": user["id"],
        "line_items": [line_item],
        "metadata": {
            "user_id": user["id"],
            "automatic_discount": automatic_discount,
            "premium_promotion_id": promotion.get("id", "") if automatic_discount == "promotion" else "",
            "premium_promotion_percent": str(promotion_percent) if automatic_discount == "promotion" else "",
            "twitch_discount": "true" if automatic_discount == "twitch" else "false",
            "twitch_login": user.get("twitch_login", ""),
        },
        "subscription_data": {
            "metadata": {
                "user_id": user["id"],
                "automatic_discount": automatic_discount,
                "premium_promotion_id": promotion.get("id", "") if automatic_discount == "promotion" else "",
                "premium_promotion_percent": str(promotion_percent) if automatic_discount == "promotion" else "",
                "twitch_discount": "true" if automatic_discount == "twitch" else "false",
                "twitch_login": user.get("twitch_login", ""),
            }
        },
        "success_url": f"{FRONTEND_URL}/premium?checkout=success&session_id={{CHECKOUT_SESSION_ID}}",
        "cancel_url": f"{FRONTEND_URL}/premium?checkout=cancelled",
        "allow_promotion_codes": True,
        "billing_address_collection": "required",
    }
    if automatic_discount == "promotion":
        checkout_params["discounts"] = [{"coupon": await stripe_coupon_for_promotion(promotion)}]
        checkout_params.pop("allow_promotion_codes", None)
    elif automatic_discount == "twitch":
        checkout_params["discounts"] = [{"coupon": STRIPE_TWITCH_COUPON_ID}]
        checkout_params.pop("allow_promotion_codes", None)
    customer_id = user.get("stripe_customer_id")
    if not customer_id:
        customer = stripe.Customer.create(
            email=user.get("email") or None,
            name=user.get("name") or None,
            metadata={"user_id": user["id"]},
        )
        customer_id = customer.id
        await db.users.update_one(
            {"id": user["id"]},
            {"$set": {"stripe_customer_id": customer_id, "updated_at": now_iso()}},
        )
    checkout_params["customer"] = customer_id
    session = stripe.checkout.Session.create(**checkout_params)
    return {"url": session.url}


@api_router.post("/billing/create-portal-session")
async def create_portal_session(request: Request):
    user = await request_user(request, required=True)
    user = await sync_user_from_stripe(user)
    if not STRIPE_SECRET_KEY or not user.get("stripe_customer_id"):
        raise HTTPException(status_code=400, detail="No Stripe customer is linked to this account")
    session = stripe.billing_portal.Session.create(
        customer=user["stripe_customer_id"],
        return_url=f"{FRONTEND_URL}/premium",
    )
    return {"url": session.url}


@api_router.post("/billing/confirm-checkout")
async def confirm_checkout(payload: CheckoutConfirmation, request: Request):
    user = await request_user(request, required=True)
    if not STRIPE_SECRET_KEY:
        raise HTTPException(status_code=503, detail="Stripe is not configured")
    try:
        session = stripe.checkout.Session.retrieve(payload.session_id)
    except stripe.error.StripeError:
        raise HTTPException(status_code=400, detail="Unable to verify Stripe checkout")
    session_metadata = stripe_get(session, "metadata", {}) or {}
    session_user_id = stripe_get(session_metadata, "user_id") or stripe_get(session, "client_reference_id")
    if session_user_id != user["id"]:
        raise HTTPException(status_code=403, detail="Checkout does not belong to this account")
    if stripe_get(session, "status") != "complete":
        return {"premium_status": user.get("premium_status", "inactive"), "complete": False}
    subscription_id = stripe_get(session, "subscription")
    subscription_status = "active"
    subscription = None
    if subscription_id:
        subscription = stripe.Subscription.retrieve(subscription_id)
        subscription_status = stripe_get(subscription, "status", "inactive")
    premium_status = subscription_status if subscription_grants_premium(subscription or {"status": subscription_status}) else "inactive"
    premium_cancelled = subscription_is_cancelled(subscription)
    await db.users.update_one(
        {"id": user["id"]},
        {"$set": {
            "premium_status": premium_status,
            "premium_cancel_at_period_end": bool(stripe_get(subscription, "cancel_at_period_end")) if subscription else False,
            "premium_cancelled": premium_cancelled,
            "stripe_customer_id": stripe_get(session, "customer", ""),
            "stripe_subscription_id": subscription_id or "",
            "updated_at": now_iso(),
        }},
    )
    return {"premium_status": premium_status, "complete": True}


@api_router.post("/billing/webhook")
async def stripe_webhook(request: Request):
    if not STRIPE_WEBHOOK_SECRET:
        raise HTTPException(status_code=503, detail="Stripe webhook is not configured")
    payload = await request.body()
    signature = request.headers.get("stripe-signature", "")
    try:
        event = stripe.Webhook.construct_event(payload, signature, STRIPE_WEBHOOK_SECRET)
    except (ValueError, stripe.error.SignatureVerificationError):
        raise HTTPException(status_code=400, detail="Invalid webhook")

    obj = event["data"]["object"]
    event_type = event["type"]
    user_filter = await user_filter_for_stripe_event(obj)
    if user_filter and event_type == "checkout.session.completed":
        subscription = None
        subscription_id = stripe_get(obj, "subscription", "")
        if subscription_id:
            try:
                subscription = stripe.Subscription.retrieve(subscription_id)
            except stripe.error.StripeError:
                logging.exception("Unable to retrieve completed checkout subscription %s", subscription_id)
        premium_status = stripe_get(subscription, "status") if subscription_grants_premium(subscription) else "inactive"
        premium_cancelled = subscription_is_cancelled(subscription)
        await db.users.update_one(
            user_filter,
            {"$set": {
                "premium_status": premium_status,
                "premium_cancel_at_period_end": bool(stripe_get(subscription, "cancel_at_period_end")) if subscription else False,
                "premium_cancelled": premium_cancelled,
                "stripe_customer_id": stripe_get(obj, "customer", ""),
                "stripe_subscription_id": subscription_id,
                "updated_at": now_iso(),
            }},
        )
    elif user_filter and event_type in {
        "customer.subscription.created",
        "customer.subscription.updated",
        "customer.subscription.deleted",
    }:
        status = stripe_get(obj, "status", "inactive")
        premium_status = status if subscription_grants_premium(obj) else "inactive"
        premium_cancelled = subscription_is_cancelled(obj)
        await db.users.update_one(
            user_filter,
            {"$set": {
                "premium_status": premium_status,
                "premium_cancel_at_period_end": bool(stripe_get(obj, "cancel_at_period_end")),
                "premium_cancelled": premium_cancelled,
                "stripe_customer_id": stripe_get(obj, "customer", ""),
                "stripe_subscription_id": stripe_get(obj, "id", ""),
                "updated_at": now_iso(),
            }},
        )
    return {"received": True}


# Uploads ---------------------------------------------------------------
@api_router.post("/uploads")
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
):
    await require_uploader(request)
    original_name = Path(file.filename or "upload").name
    ext = Path(original_name).suffix.lower()
    allowed_extensions = {
        ".png", ".jpg", ".jpeg", ".gif", ".webp", ".jfif",
        ".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac",
        ".zip", ".rar", ".7z", ".aep", ".prfpset", ".mogrt", ".ffx", ".cube",
    } | VIDEO_EXTENSIONS
    if ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail="This file type is not allowed")
    file_id = f"{uuid.uuid4().hex}{ext}"
    if ext in VIDEO_EXTENSIONS:
        return await store_video_upload(file, file_id, original_name)
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"File exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)}MB limit")
    if USE_OBJECT_STORAGE:
        try:
            await asyncio.to_thread(
                s3.put_object,
                Bucket=S3_BUCKET,
                Key=file_id,
                Body=content,
                ContentType=file.content_type or "application/octet-stream",
            )
        except Exception:
            logging.exception("Object storage upload failed")
            raise HTTPException(status_code=502, detail="Upload storage is temporarily unavailable")
        size = len(content)
    else:
        dest = UPLOAD_DIR / file_id
        dest.write_bytes(content)
        size = dest.stat().st_size
    return {
        "url": f"/api/uploads/{file_id}",
        "filename": original_name,
        "original_filename": original_name,
        "size": size,
    }


async def store_video_upload(file: UploadFile, file_id: str, original_name: str) -> dict:
    """Videos can be large, so they are copied in chunks instead of read into memory."""
    dest = UPLOAD_DIR / file_id
    size = 0
    try:
        with open(dest, "wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_VIDEO_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail=f"Video exceeds the {MAX_VIDEO_UPLOAD_BYTES // (1024 * 1024)}MB limit")
                out.write(chunk)
        if USE_OBJECT_STORAGE:
            try:
                await asyncio.to_thread(
                    s3.upload_file,
                    str(dest),
                    S3_BUCKET,
                    file_id,
                    ExtraArgs={"ContentType": file.content_type or mimetypes.guess_type(original_name)[0] or "video/mp4"},
                )
            except Exception:
                logging.exception("Object storage video upload failed")
                raise HTTPException(status_code=502, detail="Upload storage is temporarily unavailable")
            finally:
                dest.unlink(missing_ok=True)
    except HTTPException:
        dest.unlink(missing_ok=True)
        raise
    return {
        "url": f"/api/uploads/{file_id}",
        "filename": original_name,
        "original_filename": original_name,
        "size": size,
    }


async def upload_asset_for_filename(filename: str):
    path = f"/api/uploads/{filename}"
    return await db.assets.find_one(
        {"$or": [{"file_url": path}, {"video_renditions.file_url": path}]},
        {"_id": 0},
    )


def download_disposition(name: str) -> str:
    """The header that names a download. Headers only take basic characters, so the real
    name goes in filename* (encoded, read by every current browser) and filename holds a
    plain version for anything older."""
    clean = re.sub(r"[\x00-\x1f\x7f]+", " ", name or "").strip() or "download"
    stem, ext = (
        re.sub(r'["\\%;]+', "_", unicodedata.normalize("NFKD", part).encode("ascii", "ignore").decode())
        for part in os.path.splitext(clean)
    )
    if not re.search(r"[A-Za-z0-9]", stem):
        stem = "download"  # nothing readable is left, e.g. a name written entirely in Japanese
    return f"attachment; filename=\"{stem.strip()}{ext}\"; filename*=UTF-8''{quote(clean.encode('utf-8', 'replace'), safe='')}"


async def build_upload_access_url(
    filename: str,
    asset: Optional[dict],
    request: Request,
    download: int = 0,
    name: Optional[str] = None,
):
    if USE_OBJECT_STORAGE:
        if S3_PUBLIC_BASE_URL and not download and (not asset or asset.get("category") != "Premium"):
            return f"{S3_PUBLIC_BASE_URL}/{quote(filename)}"
        try:
            return await asyncio.to_thread(
                s3.generate_presigned_url,
                "get_object",
                Params={
                    "Bucket": S3_BUCKET,
                    "Key": filename,
                    **({"ResponseContentDisposition": download_disposition(name or filename)} if download else {}),
                },
                ExpiresIn=900,
            )
        except Exception:
            logging.exception("Object storage download failed")
            raise HTTPException(status_code=404, detail="File not found")

    params = {}
    if download:
        params["download"] = "1"
    if name:
        params["name"] = name
    suffix = f"?{urlencode(params)}" if params else ""
    return f"{str(request.base_url).rstrip('/')}/api/uploads/{quote(filename)}{suffix}"


@api_router.get("/uploads/{filename}/direct")
async def upload_direct_url(
    request: Request,
    filename: str,
    download: int = 0,
    name: Optional[str] = None,
):
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    asset = await upload_asset_for_filename(filename)
    await require_upload_file_access(request, asset)
    if await thumbnail_preview_redirect(request, filename):
        raise HTTPException(status_code=402, detail="Premium subscription required")
    url = await build_upload_access_url(filename, asset, request, download=download, name=name)
    return {"url": url, "expires_in_seconds": 900 if USE_OBJECT_STORAGE else None}


@api_router.get("/uploads/{filename}")
async def serve_upload(
    request: Request,
    filename: str,
    download: int = 0,
    name: Optional[str] = None,
):
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    asset = await upload_asset_for_filename(filename)
    await require_upload_file_access(request, asset)
    preview = await thumbnail_preview_redirect(request, filename)
    if preview:
        return RedirectResponse(preview, status_code=307, headers={"Cache-Control": "no-store"})

    if USE_OBJECT_STORAGE:
        url = await build_upload_access_url(filename, asset, request, download=download, name=name)
        return RedirectResponse(url, status_code=307)

    file_path = UPLOAD_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")

    file_size = file_path.stat().st_size
    media_type, _ = mimetypes.guess_type(str(file_path))
    media_type = media_type or "application/octet-stream"

    headers: dict = {"Accept-Ranges": "bytes"}
    if download:
        headers["Content-Disposition"] = download_disposition(name or filename)

    range_header = request.headers.get("range") or request.headers.get("Range")
    if range_header:
        m = re.match(r"bytes=(\d+)-(\d*)", range_header)
        if m:
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else file_size - 1
            end = min(end, file_size - 1)
            if start > end:
                raise HTTPException(status_code=416, detail="Invalid range")
            length = end - start + 1

            def stream_range():
                with open(file_path, "rb") as f:
                    f.seek(start)
                    remaining = length
                    chunk = 64 * 1024
                    while remaining > 0:
                        data = f.read(min(chunk, remaining))
                        if not data:
                            break
                        remaining -= len(data)
                        yield data

            headers.update({
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Content-Length": str(length),
            })
            return StreamingResponse(
                stream_range(),
                status_code=206,
                headers=headers,
                media_type=media_type,
            )

    return FileResponse(file_path, headers=headers, media_type=media_type)


# Assets ----------------------------------------------------------------
@api_router.get("/assets", response_model=List[Asset])
async def list_assets(
    request: Request,
    category: Optional[str] = None,
    creator: Optional[str] = None,
    pack_id: Optional[str] = None,
    search: Optional[str] = None,
):
    q = {}
    if category:
        q["category"] = category
    if creator:
        q["creator_tag"] = creator
    if pack_id:
        q["pack_id"] = pack_id
    if search:
        q["title"] = {"$regex": search, "$options": "i"}
    docs = await db.assets.find(q, {"_id": 0}).sort("created_at", -1).to_list(2000)
    user = await request_user(request)
    can_manage = can_manage_assets(user)
    for doc in docs:
        doc["has_external_url"] = bool(doc.get("external_url"))
        if doc.get("category") == "Premium" and not can_manage:
            doc["external_url"] = ""
            # Moderators keep the plain address, because the edit form saves it back.
            doc["thumbnail_url"] = premium_media_url(doc)
            if doc.get("is_video"):
                doc["file_url"] = ""
                doc["original_filename"] = ""
                doc["video_renditions"] = []
                doc["video_error"] = ""
    if not can_manage:
        # Members only see Premium videos that are ready to play.
        docs = [
            doc for doc in docs
            if not doc.get("is_video") or doc.get("video_status", "ready") in {"", "ready"}
        ]
    return docs


@api_router.post("/assets", response_model=Asset)
async def create_asset(payload: AssetCreate, request: Request):
    user = await require_uploader(request)
    data = normalize_premium_video_payload(normalize_asset_video_payload(payload.model_dump()))
    if user_is_temp_mod(user) and data.get("category") == "Premium":
        raise HTTPException(status_code=403, detail="Temporary moderators cannot publish Premium assets")
    if data.get("is_video"):
        data.update(fresh_video_state(data))
    asset = Asset(**data)
    await db.assets.insert_one(asset.model_dump())
    if asset.is_video:
        schedule_video_job(asset.id)
    premium_thumbnail_changed(asset.model_dump())
    return asset


@api_router.patch("/assets/{asset_id}", response_model=Asset)
async def update_asset(
    asset_id: str, payload: AssetUpdate, request: Request
):
    user = await require_uploader(request)
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "No fields to update")

    existing = await db.assets.find_one({"id": asset_id}, {"_id": 0})
    if not existing:
        raise HTTPException(404, "Asset not found")

    next_category = updates.get("category") or existing.get("category")
    if user_is_temp_mod(user) and (existing.get("category") == "Premium" or next_category == "Premium"):
        raise HTTPException(status_code=403, detail="Temporary moderators cannot edit Premium assets")
    if next_category == "Videos":
        candidate = {**existing, **updates, "category": "Videos"}
        normalize_asset_video_payload(candidate)
        updates["file_url"] = ""
        updates["original_filename"] = ""
        updates["is_updated"] = False
        updates["updated_at"] = ""

    # Re-check the watch-only flag against the merged asset whenever it could change.
    reschedule_video = False
    if {"is_video", "category", "file_url", "external_url"} & set(updates):
        merged = normalize_premium_video_payload({**existing, **updates, "category": next_category})
        updates["is_video"] = merged["is_video"]
        if merged["is_video"] and merged.get("video_source") == "drive" and merged.get("external_url", "") != (existing.get("external_url") or ""):
            # A new Drive link means a new import; drop the copy of the old one.
            merged["file_url"] = ""
            merged["original_filename"] = ""
        if merged["is_video"]:
            for key in ("video_source", "file_url", "external_url", "original_filename"):
                updates[key] = merged.get(key, "")
            source_changed = (
                not existing.get("is_video")
                or merged.get("video_source") != existing.get("video_source")
                or merged.get("file_url", "") != (existing.get("file_url") or "")
                or merged.get("external_url", "") != (existing.get("external_url") or "")
            )
            if source_changed:
                updates.update(fresh_video_state(merged))
                reschedule_video = True

    update_markable = next_category in {"Overlays", "Sound FX"}
    if updates.get("is_updated") is True:
        if update_markable:
            updates["updated_at"] = now_iso()
        else:
            updates["is_updated"] = False
            updates["updated_at"] = ""
    elif updates.get("is_updated") is False:
        updates["updated_at"] = ""

    res = await db.assets.update_one({"id": asset_id}, {"$set": updates})
    if res.matched_count == 0:
        raise HTTPException(404, "Asset not found")
    if reschedule_video:
        schedule_video_job(asset_id)
    doc = await db.assets.find_one({"id": asset_id}, {"_id": 0})
    premium_thumbnail_changed(doc)
    return doc


@api_router.delete("/assets/{asset_id}")
async def delete_asset(asset_id: str, request: Request):
    await require_delete_access(request)
    res = await db.assets.delete_one({"id": asset_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Asset not found")
    return {"ok": True}


# Hidden setup/products page -------------------------------------------
async def setup_page_payload(request: Request) -> dict:
    settings = await db.setup_page_settings.find_one({"id": "main"}, {"_id": 0})
    defaults = SetupPageSettings().model_dump()
    settings = {**defaults, **(settings or {})}
    if not settings.get("background_url"):
        settings["background_url"] = defaults["background_url"]
    categories = await db.setup_categories.find({}, {"_id": 0}).sort([("sort_order", 1), ("created_at", 1)]).to_list(500)
    items = await db.setup_items.find({}, {"_id": 0}).sort([("sort_order", 1), ("created_at", 1)]).to_list(1000)
    user = await request_user(request)
    return {
        "settings": settings,
        "categories": categories,
        "items": items,
        "can_edit": can_upload_assets(user),
    }


@api_router.get("/setup-page")
async def get_setup_page(request: Request):
    return await setup_page_payload(request)


@api_router.patch("/moderator/setup-page/settings")
async def update_setup_page_settings(payload: SetupPageSettingsUpdate, request: Request):
    await require_uploader(request)
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updates["updated_at"] = now_iso()
    await db.setup_page_settings.update_one(
        {"id": "main"},
        {"$set": updates, "$setOnInsert": {"id": "main"}},
        upsert=True,
    )
    return await setup_page_payload(request)


@api_router.post("/moderator/setup-page/categories", response_model=SetupCategory)
async def create_setup_category(payload: SetupCategoryCreate, request: Request):
    await require_uploader(request)
    data = payload.model_dump()
    data["name"] = data.get("name", "").strip()
    if not data["name"]:
        raise HTTPException(400, "Category name is required")
    category = SetupCategory(**data)
    await db.setup_categories.insert_one(category.model_dump())
    return category


@api_router.patch("/moderator/setup-page/categories/{category_id}", response_model=SetupCategory)
async def update_setup_category(category_id: str, payload: SetupCategoryUpdate, request: Request):
    await require_uploader(request)
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if "name" in updates:
        updates["name"] = updates["name"].strip()
        if not updates["name"]:
            raise HTTPException(400, "Category name is required")
    updates["updated_at"] = now_iso()
    res = await db.setup_categories.update_one({"id": category_id}, {"$set": updates})
    if res.matched_count == 0:
        raise HTTPException(404, "Category not found")
    doc = await db.setup_categories.find_one({"id": category_id}, {"_id": 0})
    return doc


@api_router.delete("/moderator/setup-page/categories/{category_id}")
async def delete_setup_category(category_id: str, request: Request):
    await require_uploader(request)
    res = await db.setup_categories.delete_one({"id": category_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Category not found")
    await db.setup_items.delete_many({"category_id": category_id})
    return {"ok": True}


@api_router.post("/moderator/setup-page/items", response_model=SetupItem)
async def create_setup_item(payload: SetupItemCreate, request: Request):
    await require_uploader(request)
    data = payload.model_dump()
    data["name"] = data.get("name", "").strip()
    data["amazon_url"] = data.get("amazon_url", "").strip()
    if not data["name"]:
        raise HTTPException(400, "Item name is required")
    if not data["amazon_url"]:
        raise HTTPException(400, "Link is required")
    category = await db.setup_categories.find_one({"id": data.get("category_id")}, {"_id": 0, "id": 1})
    if not category:
        raise HTTPException(400, "Choose a valid category")
    item = SetupItem(**data)
    await db.setup_items.insert_one(item.model_dump())
    return item


@api_router.patch("/moderator/setup-page/items/{item_id}", response_model=SetupItem)
async def update_setup_item(item_id: str, payload: SetupItemUpdate, request: Request):
    await require_uploader(request)
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if "name" in updates:
        updates["name"] = updates["name"].strip()
        if not updates["name"]:
            raise HTTPException(400, "Item name is required")
    if "amazon_url" in updates:
        updates["amazon_url"] = updates["amazon_url"].strip()
        if not updates["amazon_url"]:
            raise HTTPException(400, "Link is required")
    if "category_id" in updates:
        category = await db.setup_categories.find_one({"id": updates["category_id"]}, {"_id": 0, "id": 1})
        if not category:
            raise HTTPException(400, "Choose a valid category")
    updates["updated_at"] = now_iso()
    res = await db.setup_items.update_one({"id": item_id}, {"$set": updates})
    if res.matched_count == 0:
        raise HTTPException(404, "Item not found")
    doc = await db.setup_items.find_one({"id": item_id}, {"_id": 0})
    return doc


@api_router.delete("/moderator/setup-page/items/{item_id}")
async def delete_setup_item(item_id: str, request: Request):
    await require_uploader(request)
    res = await db.setup_items.delete_one({"id": item_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Item not found")
    return {"ok": True}


@api_router.post("/assets/{asset_id}/download")
async def increment_download(asset_id: str, request: Request):
    asset = await db.assets.find_one({"id": asset_id}, {"_id": 0})
    if not asset:
        raise HTTPException(404, "Asset not found")
    await require_asset_access(request, asset)
    if is_premium_video(asset):
        raise HTTPException(400, "Premium videos are watch-only")
    res = await db.assets.update_one({"id": asset_id}, {"$inc": {"download_count": 1}})
    if res.matched_count == 0:
        raise HTTPException(404, "Asset not found")
    await db.analytics_downloads.insert_one({
        "asset_id": asset_id,
        "title": asset.get("title", ""),
        "category": asset.get("category", ""),
        "timestamp": time.time(),
        "date": utc_day_from_ts(),
    })
    doc = await db.assets.find_one({"id": asset_id}, {"_id": 0})
    return {"download_count": doc["download_count"]}


@api_router.post("/assets/{asset_id}/view")
async def increment_video_view(asset_id: str, request: Request):
    asset = await db.assets.find_one({"id": asset_id}, {"_id": 0})
    if not asset:
        raise HTTPException(404, "Asset not found")
    if asset.get("category") != "Videos" and not is_premium_video(asset):
        raise HTTPException(400, "Views can only be tracked for video assets")
    if is_premium_video(asset):
        await require_asset_access(request, asset)
    res = await db.assets.update_one({"id": asset_id}, {"$inc": {"view_count": 1}})
    if res.matched_count == 0:
        raise HTTPException(404, "Asset not found")
    await db.analytics_video_views.insert_one({
        "asset_id": asset_id,
        "title": asset.get("title", ""),
        "category": asset.get("category", ""),
        "timestamp": time.time(),
        "date": utc_day_from_ts(),
    })
    doc = await db.assets.find_one({"id": asset_id}, {"_id": 0})
    return {"view_count": int(doc.get("view_count") or 0)}


@api_router.post("/assets/{asset_id}/premium-download-link", response_model=PremiumDownloadLink)
async def create_premium_download_link(asset_id: str, request: Request):
    user = await request_user(request, required=True)
    asset = await db.assets.find_one({"id": asset_id}, {"_id": 0})
    if not asset:
        raise HTTPException(404, "Asset not found")
    await require_asset_access(request, asset)
    if asset.get("category") != "Premium":
        raise HTTPException(400, "Temporary links are only required for Premium assets")
    if is_premium_video(asset):
        raise HTTPException(400, "Premium videos are watch-only")
    if not asset.get("external_url"):
        raise HTTPException(404, "This Premium asset does not have an external link")

    access_mode = "moderator" if can_manage_assets(user) else "premium"
    now_ts = int(time.time())
    expires_at = now_ts + PREMIUM_DOWNLOAD_LINK_TTL_SECONDS
    token = secrets.token_urlsafe(32)
    await db.premium_download_links.delete_many({"expires_at": {"$lte": now_ts}})
    await db.premium_download_links.insert_one({
        "id": token,
        "token": token,
        "asset_id": asset["id"],
        "user_id": user["id"],
        "title": asset.get("title", "Premium download"),
        "external_url": asset["external_url"],
        "access_mode": access_mode,
        "user_role": user.get("role", "Viewer"),
        "created_at": now_ts,
        "expires_at": expires_at,
    })
    await db.assets.update_one({"id": asset_id}, {"$inc": {"download_count": 1}})
    await db.analytics_downloads.insert_one({
        "asset_id": asset_id,
        "title": asset.get("title", ""),
        "category": asset.get("category", ""),
        "timestamp": now_ts,
        "date": utc_day_from_ts(now_ts),
        "premium_link": True,
    })
    return {
        "url": f"{FRONTEND_URL}/download/{token}",
        "token": token,
        "expires_at": expires_at,
        "expires_in_seconds": PREMIUM_DOWNLOAD_LINK_TTL_SECONDS,
    }


@api_router.get("/premium-downloads/{token}")
async def get_premium_download(token: str, request: Request):
    user = await request_user(request, required=True)
    if user.get("role") not in {"Admin", "Uploader"}:
        user = await sync_user_from_stripe(user)
    link = await db.premium_download_links.find_one({"token": token}, {"_id": 0})
    if not link:
        raise HTTPException(404, "Temporary link not found")
    now_ts = int(time.time())
    if int(link.get("expires_at", 0)) <= now_ts:
        await db.premium_download_links.delete_one({"token": token})
        raise HTTPException(410, "Temporary link expired")
    if link.get("user_id") != user.get("id"):
        raise HTTPException(403, "This temporary link belongs to another signed-in account")
    if not has_premium_access(user):
        raise HTTPException(status_code=402, detail="Premium subscription required")
    require_premium_terms(user)

    return {
        "title": link.get("title", "Premium download"),
        "asset_id": link.get("asset_id", ""),
        "download_url": link.get("external_url", ""),
        "access_mode": link.get("access_mode", "premium"),
        "access_label": "Moderator access" if link.get("access_mode") == "moderator" else "Premium checked",
        "expires_at": link.get("expires_at"),
        "seconds_remaining": max(0, int(link.get("expires_at", 0)) - now_ts),
        "single_use": False,
        "encrypted": True,
    }


# Premium videos (watch-only) ---------------------------------------------
def premium_video_ids(asset: dict) -> str:
    match = re.match(r"^/api/uploads/([^/?#]+)$", asset.get("file_url") or "")
    if not match or Path(match.group(1)).name != match.group(1):
        raise HTTPException(404, "Video file not found")
    return match.group(1)


@api_router.post("/assets/{asset_id}/stream-token")
async def create_premium_video_stream_token(asset_id: str, request: Request):
    user = await request_user(request, required=True)
    asset = await db.assets.find_one({"id": asset_id}, {"_id": 0})
    if not asset or not is_premium_video(asset):
        raise HTTPException(404, "Video not found")
    await require_asset_access(request, asset)
    watermark = user.get("email") or user.get("name") or user["id"][:8]
    if asset.get("video_source") == "youtube":
        # YouTube plays through its official embed; the ID is only handed to members.
        return {
            "kind": "youtube",
            "youtube_id": youtube_video_id(asset.get("external_url", "")),
            "watermark": watermark,
            "qualities": [],
        }
    if asset.get("video_status") == "importing" or not asset.get("file_url"):
        raise HTTPException(409, "This video is still being prepared. Check back in a few minutes.")
    if asset.get("video_status") == "failed":
        raise HTTPException(409, "This video couldn't be prepared. A moderator needs to fix it.")
    premium_video_ids(asset)
    qualities = [{"height": 0, "label": f"{asset['video_height']}p" if asset.get("video_height") else "Original", "original": True}]
    qualities += [
        {"height": int(item["height"]), "label": f"{int(item['height'])}p", "original": False}
        for item in sorted(asset.get("video_renditions") or [], key=lambda item: -int(item.get("height") or 0))
    ]
    now_ts = int(time.time())
    expires_at = now_ts + VIDEO_STREAM_TOKEN_TTL_SECONDS
    token = jwt.encode(
        {"typ": "video-stream", "sub": user["id"], "aid": asset_id, "iat": now_ts, "exp": expires_at},
        JWT_SECRET,
        algorithm="HS256",
    )
    return {
        "kind": "file",
        "url": f"/api/assets/{asset_id}/stream?t={quote(token)}",
        "expires_at": expires_at,
        "expires_in_seconds": VIDEO_STREAM_TOKEN_TTL_SECONDS,
        # Shown over the picture so a screen recording can be traced back to the account.
        "watermark": watermark,
        "qualities": qualities,
        "source_height": int(asset.get("video_height") or 0),
        "renditions_status": asset.get("video_renditions_status") or "",
    }


@api_router.get("/assets/{asset_id}/stream")
async def stream_premium_video(asset_id: str, request: Request, t: str = "", q: int = 0):
    try:
        claims = jwt.decode(t, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Video session expired")
    if claims.get("typ") != "video-stream" or claims.get("aid") != asset_id:
        raise HTTPException(status_code=401, detail="Video session expired")
    user = await db.users.find_one({"id": claims.get("sub")}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="Video session expired")
    if not can_manage_assets(user):
        if not has_premium_access(user):
            raise HTTPException(status_code=402, detail="Premium subscription required")
        require_premium_terms(user)
    asset = await db.assets.find_one({"id": asset_id}, {"_id": 0})
    if not asset or not is_premium_video(asset) or not asset.get("file_url"):
        raise HTTPException(404, "Video not found")
    if q:
        rendition = next((item for item in asset.get("video_renditions") or [] if int(item.get("height") or 0) == q), None)
        if not rendition:
            raise HTTPException(404, "That quality isn't available")
        filename = premium_video_ids({"file_url": rendition.get("file_url")})
    else:
        filename = premium_video_ids(asset)

    # Players always ask for byte ranges; a plain whole-file GET is a download attempt.
    range_header = request.headers.get("range") or ""
    match = re.match(r"bytes=(\d+)-(\d*)$", range_header.strip())
    if not match:
        raise HTTPException(status_code=416, detail="Premium videos can only be watched on the site")

    media_type = mimetypes.guess_type(filename)[0] or "video/mp4"
    if USE_OBJECT_STORAGE:
        try:
            head = await asyncio.to_thread(s3.head_object, Bucket=S3_BUCKET, Key=filename)
        except Exception:
            raise HTTPException(404, "Video file not found")
        file_size = int(head.get("ContentLength") or 0)
        media_type = head.get("ContentType") or media_type
    else:
        file_path = UPLOAD_DIR / filename
        if not file_path.exists():
            raise HTTPException(404, "Video file not found")
        file_size = file_path.stat().st_size

    start = int(match.group(1))
    end = int(match.group(2)) if match.group(2) else file_size - 1
    # Serve in bounded pieces so no single response is the whole file.
    end = min(end, file_size - 1, start + VIDEO_STREAM_CHUNK_BYTES - 1)
    if start >= file_size or start > end:
        raise HTTPException(status_code=416, detail="Invalid range", headers={"Content-Range": f"bytes */{file_size}"})
    length = end - start + 1
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Content-Length": str(length),
        "Content-Disposition": "inline",
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    }

    if USE_OBJECT_STORAGE:
        try:
            obj = await asyncio.to_thread(s3.get_object, Bucket=S3_BUCKET, Key=filename, Range=f"bytes={start}-{end}")
        except Exception:
            logging.exception("Premium video stream failed")
            raise HTTPException(404, "Video file not found")
        body = obj["Body"]

        async def iter_s3():
            try:
                while True:
                    chunk = await asyncio.to_thread(body.read, 256 * 1024)
                    if not chunk:
                        break
                    yield chunk
            finally:
                await asyncio.to_thread(body.close)

        return StreamingResponse(iter_s3(), status_code=206, headers=headers, media_type=media_type)

    def iter_file():
        with open(file_path, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                data = f.read(min(256 * 1024, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    return StreamingResponse(iter_file(), status_code=206, headers=headers, media_type=media_type)


# Premium video processing (Drive import + quality copies) ----------------
class VideoImportError(Exception):
    pass


_video_jobs_running: set = set()
_video_job_slot = asyncio.Semaphore(1)  # one conversion at a time keeps the API responsive


def find_ffmpeg() -> str:
    explicit = os.environ.get("FFMPEG_PATH", "")
    if explicit and Path(explicit).exists():
        return explicit
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg  # bundled static ffmpeg (requirements.txt)
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return ""


def fresh_video_state(data: dict) -> dict:
    source = data.get("video_source")
    return {
        "video_rev": uuid.uuid4().hex,
        "video_status": "importing" if source == "drive" and not data.get("file_url") else "ready",
        "video_error": "",
        "video_height": 0,
        "video_renditions": [],
        "video_renditions_status": "" if source == "youtube" else "pending",
    }


def schedule_video_job(asset_id: str) -> None:
    if asset_id in _video_jobs_running:
        # The running job notices the new revision and stops; queue another pass after it.
        asyncio.get_running_loop().call_later(5, schedule_video_job, asset_id)
        return
    _video_jobs_running.add(asset_id)

    async def runner():
        try:
            async with _video_job_slot:
                await process_premium_video(asset_id)
        except Exception:
            logging.exception("Premium video processing failed for %s", asset_id)
            await db.assets.update_one(
                {"id": asset_id},
                {"$set": {"video_renditions_status": "failed", "video_error": "Processing stopped unexpectedly"}},
            )
        finally:
            _video_jobs_running.discard(asset_id)

    asyncio.get_running_loop().create_task(runner())


def drive_filename(response) -> str:
    disposition = response.headers.get("content-disposition", "")
    match = re.search(r"filename\*=UTF-8''([^;]+)", disposition) or re.search(r'filename="?([^";]+)"?', disposition)
    if not match:
        return ""
    from urllib.parse import unquote
    return Path(unquote(match.group(1))).name


def download_drive_file(file_id: str, workdir: Path) -> tuple:
    """Copies a Drive file shared as "Anyone with the link" into a temp file."""
    session = requests.Session()
    name = ""
    if GOOGLE_DRIVE_API_KEY:
        meta = session.get(
            f"https://www.googleapis.com/drive/v3/files/{file_id}",
            params={"fields": "name,mimeType,size", "key": GOOGLE_DRIVE_API_KEY, "supportsAllDrives": "true"},
            timeout=30,
        )
        if meta.status_code in (403, 404):
            raise VideoImportError("Google Drive couldn't open that file. Share it as \"Anyone with the link\".")
        meta.raise_for_status()
        name = meta.json().get("name", "")
        url = f"https://www.googleapis.com/drive/v3/files/{file_id}"
        params = {"alt": "media", "key": GOOGLE_DRIVE_API_KEY, "supportsAllDrives": "true"}
    else:
        url = "https://drive.usercontent.google.com/download"
        params = {"id": file_id, "export": "download", "confirm": "t"}

    for attempt in range(2):
        response = session.get(url, params=params, stream=True, timeout=(20, 180))
        try:
            if response.status_code in (401, 403, 404):
                raise VideoImportError("Google Drive couldn't open that file. Share it as \"Anyone with the link\".")
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if content_type.startswith("text/html"):
                page = response.text
                # Large files show a "can't scan for viruses" page; its form carries the real download.
                fields = dict(re.findall(r'name="(id|export|confirm|uuid|at)" value="([^"]*)"', page))
                if attempt == 0 and fields.get("id"):
                    params = fields
                    continue
                raise VideoImportError("Google Drive didn't hand over the file. Check it's shared as \"Anyone with the link\" and isn't over its download limit.")
            name = drive_filename(response) or name or f"{file_id}.mp4"
            target = workdir / f"source{Path(name).suffix.lower() or '.mp4'}"
            size = 0
            with open(target, "wb") as out:
                for chunk in response.iter_content(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_VIDEO_UPLOAD_BYTES:
                        raise VideoImportError(f"That video is over the {MAX_VIDEO_UPLOAD_BYTES // (1024 * 1024)}MB limit.")
                    out.write(chunk)
            if size == 0:
                raise VideoImportError("Google Drive sent an empty file.")
            return target, name, content_type
        finally:
            response.close()
    raise VideoImportError("Google Drive didn't hand over the file.")


async def store_local_file(path: Path, key: str, content_type: str) -> None:
    if USE_OBJECT_STORAGE:
        await asyncio.to_thread(s3.upload_file, str(path), S3_BUCKET, key, ExtraArgs={"ContentType": content_type})
    else:
        await asyncio.to_thread(shutil.copyfile, path, UPLOAD_DIR / key)


async def fetch_stored_file(filename: str, workdir: Path) -> Path:
    if USE_OBJECT_STORAGE:
        target = workdir / filename
        await asyncio.to_thread(s3.download_file, S3_BUCKET, filename, str(target))
        return target
    target = UPLOAD_DIR / filename
    if not target.exists():
        raise VideoImportError("The uploaded video file is missing.")
    return target


def run_ffmpeg(args: list, timeout: int = 4 * 3600) -> subprocess.CompletedProcess:
    command = list(args)
    if os.name != "nt" and shutil.which("nice"):
        command = ["nice", "-n", "19", *command]  # conversions never slow down the site
    return subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=timeout)


def probe_video_size(ffmpeg: str, path: Path) -> tuple:
    result = run_ffmpeg([ffmpeg, "-hide_banner", "-nostdin", "-i", str(path)], timeout=120)
    match = re.search(r"Stream #\S+.*?Video:.*?\b(\d{2,5})x(\d{2,5})\b", result.stderr)
    if not match:
        raise VideoImportError("That file doesn't contain a video stream ffmpeg can read.")
    return int(match.group(1)), int(match.group(2))


async def process_premium_video(asset_id: str) -> None:
    asset = await db.assets.find_one({"id": asset_id}, {"_id": 0})
    if not asset or not is_premium_video(asset):
        return
    rev = asset.get("video_rev") or ""
    source = asset.get("video_source") or "upload"

    async def save(fields: dict) -> bool:
        # Only write if the asset hasn't been edited since this job started.
        res = await db.assets.update_one({"id": asset_id, "video_rev": rev}, {"$set": fields})
        return res.matched_count == 1

    workdir = Path(tempfile.mkdtemp(prefix="ea-video-"))
    try:
        if source == "youtube":
            if not asset.get("thumbnail_url"):
                video_id = youtube_video_id(asset.get("external_url", ""))
                try:
                    thumb = await asyncio.to_thread(
                        requests.get, f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg", timeout=20
                    )
                    if thumb.ok and thumb.headers.get("content-type", "").startswith("image/"):
                        key = f"{uuid.uuid4().hex}.jpg"
                        local = workdir / key
                        local.write_bytes(thumb.content)
                        await store_local_file(local, key, "image/jpeg")
                        await save({"thumbnail_url": f"/api/uploads/{key}"})
                except Exception:
                    logging.warning("Could not fetch YouTube thumbnail for %s", asset_id)
            return

        file_url = asset.get("file_url") or ""
        if source == "drive" and not file_url:
            try:
                local, name, content_type = await asyncio.to_thread(
                    download_drive_file, drive_file_id(asset.get("external_url", "")), workdir
                )
            except VideoImportError as exc:
                await save({"video_status": "failed", "video_error": str(exc)})
                return
            except requests.RequestException:
                await save({"video_status": "failed", "video_error": "Couldn't reach Google Drive. Edit and save the asset to try again."})
                return
            ext = local.suffix.lower()
            if ext not in VIDEO_EXTENSIONS:
                await save({"video_status": "failed", "video_error": "That Drive file isn't an MP4, WebM, MOV or M4V video."})
                return
            key = f"{uuid.uuid4().hex}{ext}"
            await store_local_file(local, key, content_type if content_type.startswith("video/") else (mimetypes.guess_type(name)[0] or "video/mp4"))
            file_url = f"/api/uploads/{key}"
            if not await save({"file_url": file_url, "original_filename": name, "video_status": "ready", "video_error": ""}):
                return
            source_path = local
        else:
            filename = premium_video_ids({"file_url": file_url})
            try:
                source_path = await fetch_stored_file(filename, workdir)
            except VideoImportError as exc:
                await save({"video_status": "failed", "video_error": str(exc)})
                return

        ffmpeg = find_ffmpeg()
        if not ffmpeg or not VIDEO_TRANSCODE_ENABLED:
            await save({"video_renditions_status": "unavailable"})
            return
        try:
            width, height = await asyncio.to_thread(probe_video_size, ffmpeg, source_path)
        except VideoImportError as exc:
            await save({"video_renditions_status": "failed", "video_error": str(exc)})
            return
        short_side = min(width, height)
        fields = {"video_height": short_side}
        if not asset.get("thumbnail_url"):
            key = f"{uuid.uuid4().hex}.jpg"
            frame = workdir / key
            result = await asyncio.to_thread(run_ffmpeg, [
                ffmpeg, "-hide_banner", "-nostdin", "-y", "-ss", "2", "-i", str(source_path),
                "-frames:v", "1", "-vf", "scale='min(1280,iw)':-2", "-q:v", "3", str(frame),
            ], 300)
            if result.returncode == 0 and frame.exists():
                await store_local_file(frame, key, "image/jpeg")
                fields["thumbnail_url"] = f"/api/uploads/{key}"
        targets = sorted(h for h in VIDEO_RENDITION_HEIGHTS if h < short_side)
        fields["video_renditions_status"] = "processing" if targets else "done"
        if not await save(fields) or not targets:
            return

        base = Path(premium_video_ids({"file_url": file_url})).stem
        renditions = []
        for target in targets:  # smallest first, so a light option is ready soonest
            key = f"{base}_{target}p.mp4"
            out = workdir / key
            result = await asyncio.to_thread(run_ffmpeg, [
                ffmpeg, "-hide_banner", "-nostdin", "-y", "-i", str(source_path),
                "-map", "0:v:0", "-map", "0:a:0?",
                # Scale the short side, so portrait videos get the same treatment.
                "-vf", f"scale='if(gt(iw,ih),-2,{target})':'if(gt(iw,ih),{target},-2)'",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                "-threads", "2", "-c:a", "aac", "-b:a", "128k", "-ac", "2",
                "-movflags", "+faststart", str(out),
            ])
            if result.returncode != 0 or not out.exists():
                logging.error("ffmpeg failed for %s at %sp: %s", asset_id, target, result.stderr[-800:])
                await save({"video_renditions_status": "failed", "video_error": f"Couldn't make the {target}p copy."})
                return
            await store_local_file(out, key, "video/mp4")
            out.unlink(missing_ok=True)
            renditions.append({"height": target, "file_url": f"/api/uploads/{key}"})
            if not await save({"video_renditions": sorted(renditions, key=lambda item: -item["height"])}):
                return
        await save({"video_renditions_status": "done"})
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


@app.on_event("startup")
async def resume_premium_video_jobs():
    # Picks up imports and conversions that a restart or deploy interrupted.
    pending = await db.assets.find(
        {"is_video": True, "$or": [
            {"video_status": "importing"},
            {"video_renditions_status": {"$in": ["pending", "processing"]}},
        ]},
        {"_id": 0, "id": 1},
    ).to_list(200)
    for doc in pending:
        schedule_video_job(doc["id"])


# Premium thumbnails -----------------------------------------------------
# A Premium thumbnail can be the asset itself (a GIF, an overlay still...), so the
# original is only for members. Everyone else gets a small watermarked copy, made
# once and kept in storage. Members' cards use a small clean copy, and the original
# loads when they open the large view.
#
# The website reads all three from /assets/{id}/thumbnail with the login in a header,
# so no address that works (or carries a login) ever appears in the page.
PREVIEW_VERSION = "v1"
PREVIEW_MAX_SIDE = 480
CARD_MAX_SIDE = 640
PREVIEW_MAX_SECONDS = 6
_premium_thumbs: dict = {"at": 0.0, "files": {}}
_preview_slot = asyncio.Semaphore(1)  # one at a time: the API runs on a small server
_preview_ready: set = set()
_preview_failed: dict = {}


def thumbnail_filename(url: str = "") -> str:
    match = re.search(r"/api/uploads/([^/?#]+)(?:[?#].*)?$", url or "")
    return match.group(1) if match else ""


def thumbnail_key(filename: str) -> str:
    return hmac.new(JWT_SECRET.encode(), f"thumb:{filename}".encode(), hashlib.sha256).hexdigest()[:32]


def member_thumbnail_url(url: str) -> str:
    """The original, with a key so it loads where no login is sent (After Effects)."""
    filename = thumbnail_filename(url)
    return f"/api/uploads/{filename}?k={thumbnail_key(filename)}" if filename else url


def preview_storage_key(url: str) -> str:
    ext = "mp4" if is_video_filename(url) else "webp"
    source = thumbnail_filename(url) or url
    return f"premium-preview-{PREVIEW_VERSION}-{hashlib.sha256(source.encode()).hexdigest()[:24]}.{ext}"


def card_storage_key(url: str) -> str:
    """The clean copy. Its name can't be worked out from the watermarked copy's address."""
    ext = "mp4" if is_video_filename(url) else "webp"
    return f"premium-card-{PREVIEW_VERSION}-{thumbnail_key('card:' + (thumbnail_filename(url) or url))}.{ext}"


def premium_media_url(asset: dict) -> str:
    """What the website loads. What comes back depends on who is signed in."""
    thumb = asset.get("thumbnail_url") or ""
    if not thumb:
        return ""
    kind = "mp4" if is_video_filename(thumb) else "img"
    return f"/api/assets/{asset['id']}/thumbnail.{kind}?v={preview_storage_key(thumb).rsplit('.', 1)[0][-8:]}"


def premium_preview_url(asset: dict) -> str:
    thumb = asset.get("thumbnail_url") or ""
    if not thumb:
        return ""
    stem, ext = preview_storage_key(thumb).rsplit(".", 1)
    return f"/api/assets/{asset['id']}/preview.{ext}?v={stem[-8:]}"


async def premium_thumbnail_files() -> dict:
    """Uploaded file -> Premium asset it is the thumbnail of. Read on every image request, so cached."""
    if time.time() - _premium_thumbs["at"] < 60:
        return _premium_thumbs["files"]
    docs = await db.assets.find(
        {"thumbnail_url": {"$nin": ["", None]}}, {"_id": 0, "id": 1, "category": 1, "thumbnail_url": 1}
    ).to_list(10000)
    files, shared = {}, set()
    for doc in docs:
        filename = thumbnail_filename(doc.get("thumbnail_url"))
        if not filename:
            continue
        if doc.get("category") == "Premium":
            files[filename] = doc
        else:
            shared.add(filename)  # also the thumbnail of a free asset, so already public
    _premium_thumbs.update(at=time.time(), files={k: v for k, v in files.items() if k not in shared})
    return _premium_thumbs["files"]


async def thumbnail_preview_redirect(request: Request, filename: str) -> str:
    """Where to send someone who asks for a Premium original without membership ("" = let them have it)."""
    asset = (await premium_thumbnail_files()).get(filename)
    if not asset:
        return ""
    if hmac.compare_digest(request.query_params.get("k", ""), thumbnail_key(filename)):
        return ""
    if has_premium_access(await request_user(request)):
        return ""
    return premium_preview_url(asset)


def public_address(url: str) -> bool:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return False
    try:
        infos = socket.getaddrinfo(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
        return all(ipaddress.ip_address(info[4][0]).is_global for info in infos)
    except (OSError, ValueError):
        return False


def download_thumbnail(url: str, target: Path) -> str:
    for _ in range(4):
        if not public_address(url):
            raise ValueError("Thumbnail address isn't public")
        with requests.get(url, stream=True, timeout=(10, 60), allow_redirects=False) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers["location"])
                continue
            response.raise_for_status()
            size = 0
            with open(target, "wb") as out:
                for chunk in response.iter_content(256 * 1024):
                    size += len(chunk)
                    if size > MAX_UPLOAD_BYTES:
                        raise ValueError("Thumbnail is too large")
                    out.write(chunk)
            return (response.headers.get("content-type") or "").split(";")[0].strip().lower()
    raise ValueError("Too many redirects")


def watermark_layer(size: tuple) -> Image.Image:
    font = ImageFont.load_default(18)
    side = int((size[0] ** 2 + size[1] ** 2) ** 0.5) + 40
    layer = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    text = "EFFECTS ACADEMY  PREVIEW"
    step = int(draw.textlength(text, font=font)) + 46
    for row, y in enumerate(range(0, side, 74)):
        for x in range(-(row % 2) * step // 2, side, step):
            draw.text((x, y), text, font=font, fill=(255, 255, 255, 84), stroke_width=1, stroke_fill=(0, 0, 0, 70))
    layer = layer.rotate(24, resample=Image.BICUBIC)
    left, top = (side - size[0]) // 2, (side - size[1]) // 2
    return layer.crop((left, top, left + size[0], top + size[1]))


def make_image_preview(source: Path, target: Path, marked: bool = True) -> None:
    side = PREVIEW_MAX_SIDE if marked else CARD_MAX_SIDE
    with Image.open(source) as image:
        frames, durations, mark = [], [], None
        elapsed = pending = 0
        for index in range(getattr(image, "n_frames", 1)):
            image.seek(index)
            length = int(image.info.get("duration") or 100)
            # Keep about 12 frames a second for the first few seconds.
            if frames and pending < 80:
                pending += length
                durations[-1] += length
            else:
                frame = image.convert("RGBA")
                if not getattr(image, "is_animated", False):
                    frame = ImageOps.exif_transpose(frame)
                frame.thumbnail((side, side), Image.BILINEAR)
                # Flattened: a see-through overlay is no use once it has a background.
                flat = Image.new("RGBA", frame.size, (24, 24, 27, 255))
                flat.alpha_composite(frame)
                if marked:
                    mark = mark or watermark_layer(frame.size)
                    flat.alpha_composite(mark)
                frames.append(flat.convert("RGB"))
                durations.append(length)
                pending = length
            elapsed += length
            if elapsed >= PREVIEW_MAX_SECONDS * 1000:
                break
    if len(frames) == 1:
        frames[0].save(target, "WEBP", quality=60 if marked else 82, method=4)
    else:
        frames[0].save(target, "WEBP", save_all=True, append_images=frames[1:], duration=durations, loop=0, quality=50 if marked else 62, method=2)


def make_video_preview(source: Path, target: Path, workdir: Path, marked: bool = True) -> None:
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("ffmpeg isn't available")
    side = PREVIEW_MAX_SIDE if marked else CARD_MAX_SIDE
    inputs = ["-t", str(PREVIEW_MAX_SECONDS), "-i", str(source)]
    scale = f"[0:v]fps=20,scale={side}:{side}:force_original_aspect_ratio=decrease:force_divisible_by=2"
    if marked:
        mark = workdir / "mark.png"
        watermark_layer((side, side)).save(mark)
        inputs += ["-i", str(mark)]
        scale += "[v];[v][1:v]overlay=0:0"
    result = run_ffmpeg([
        ffmpeg, "-hide_banner", "-nostdin", "-y", *inputs,
        "-filter_complex", f"{scale},format=yuv420p[o]",
        "-map", "[o]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30" if marked else "26", "-threads", "1",
        "-movflags", "+faststart", str(target),
    ], 180)
    if result.returncode != 0 or not target.exists():
        raise RuntimeError(f"ffmpeg failed: {result.stderr[-300:]}")


async def preview_exists(key: str) -> bool:
    if key in _preview_ready:
        return True
    if USE_OBJECT_STORAGE:
        try:
            await asyncio.to_thread(s3.head_object, Bucket=S3_BUCKET, Key=key)
        except Exception:
            return False
    elif not (UPLOAD_DIR / key).exists():
        return False
    _preview_ready.add(key)
    return True


async def ensure_premium_preview(thumb: str, marked: bool = True) -> str:
    """Storage key of the small copy, making it first if needed ("" if it can't be made)."""
    key = preview_storage_key(thumb) if marked else card_storage_key(thumb)
    if await preview_exists(key):
        return key
    async with _preview_slot:
        if await preview_exists(key):
            return key
        if time.time() - _preview_failed.get(key, 0) < 600:
            return ""
        workdir = Path(tempfile.mkdtemp(prefix="ea-preview-"))
        try:
            filename = thumbnail_filename(thumb)
            if filename:
                source = await fetch_stored_file(filename, workdir)
            else:
                source = workdir / "source"
                await asyncio.to_thread(download_thumbnail, thumb, source)
            target = workdir / key
            if key.endswith(".mp4"):
                await asyncio.to_thread(make_video_preview, source, target, workdir, marked)
            else:
                await asyncio.to_thread(make_image_preview, source, target, marked)
            await store_local_file(target, key, "video/mp4" if key.endswith(".mp4") else "image/webp")
            _preview_ready.add(key)
            return key
        except Exception as exc:
            _preview_failed[key] = time.time()
            logging.warning("Couldn't make a small copy of Premium thumbnail %s: %s", thumb[:120], exc)
            return ""
        finally:
            await asyncio.to_thread(shutil.rmtree, workdir, True)


@api_router.get("/assets/{asset_id}/preview.{ext}")
async def premium_asset_preview(asset_id: str, ext: str):
    asset = await db.assets.find_one({"id": asset_id}, {"_id": 0, "category": 1, "thumbnail_url": 1})
    if not asset or asset.get("category") != "Premium" or not asset.get("thumbnail_url"):
        raise HTTPException(404, "Preview not found")
    key = await ensure_premium_preview(asset["thumbnail_url"])
    if not key:
        raise HTTPException(404, "Preview not available", headers={"Cache-Control": "no-store"})
    if USE_OBJECT_STORAGE:
        url = await build_upload_access_url(key, None, None)
        max_age = 86400 if S3_PUBLIC_BASE_URL else 600
        return RedirectResponse(url, status_code=307, headers={"Cache-Control": f"public, max-age={max_age}"})
    return FileResponse(UPLOAD_DIR / key, headers={"Cache-Control": "public, max-age=86400"})


async def stored_original(thumb: str) -> str:
    """Storage key of the full-size thumbnail. One hosted elsewhere is copied in the first
    time it's opened, because other sites don't let the page read their files directly."""
    filename = thumbnail_filename(thumb)
    if filename:
        return filename
    suffix = Path(urlsplit(thumb).path).suffix.lower()
    if suffix not in VIDEO_EXTENSIONS | {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif"}:
        suffix = ".jpg"
    key = f"premium-original-{thumbnail_key('original:' + thumb)}{suffix}"
    if await preview_exists(key):
        return key
    async with _preview_slot:
        if time.time() - _preview_failed.get(key, 0) < 600:
            return ""
        workdir = Path(tempfile.mkdtemp(prefix="ea-original-"))
        try:
            content_type = await asyncio.to_thread(download_thumbnail, thumb, workdir / key)
            if not content_type.startswith(("image/", "video/")):
                raise ValueError(f"not a picture or video ({content_type})")
            await store_local_file(workdir / key, key, content_type)
            _preview_ready.add(key)
            return key
        except Exception as exc:
            _preview_failed[key] = time.time()
            logging.warning("Couldn't copy Premium thumbnail %s: %s", thumb[:120], exc)
            return ""
        finally:
            await asyncio.to_thread(shutil.rmtree, workdir, True)


async def send_stored_file(key: str, headers: dict):
    """Sends a stored file through the API, without showing where it's kept."""
    media_type = mimetypes.guess_type(key)[0] or {".webp": "image/webp", ".avif": "image/avif"}.get(Path(key).suffix, "application/octet-stream")
    if not USE_OBJECT_STORAGE:
        if not (UPLOAD_DIR / key).exists():
            raise HTTPException(404, "File not found")
        return FileResponse(UPLOAD_DIR / key, headers=headers, media_type=media_type)
    try:
        stored = await asyncio.to_thread(s3.get_object, Bucket=S3_BUCKET, Key=key)
    except Exception:
        raise HTTPException(404, "File not found")
    body = stored["Body"]

    async def chunks():
        try:
            while chunk := await asyncio.to_thread(body.read, 256 * 1024):
                yield chunk
        finally:
            await asyncio.to_thread(body.close)

    return StreamingResponse(chunks(), headers={**headers, "Content-Length": str(stored["ContentLength"])}, media_type=media_type)


@api_router.get("/assets/{asset_id}/thumbnail.{kind}")
async def premium_asset_thumbnail(asset_id: str, kind: str, request: Request, size: str = "card"):
    asset = await db.assets.find_one({"id": asset_id}, {"_id": 0, "category": 1, "thumbnail_url": 1})
    if not asset or asset.get("category") != "Premium" or not asset.get("thumbnail_url"):
        raise HTTPException(404, "Thumbnail not found")
    thumb = asset["thumbnail_url"]
    if not has_premium_access(await request_user(request)):
        key = await ensure_premium_preview(thumb)
    elif size == "full":
        key = await stored_original(thumb)
    else:
        key = await ensure_premium_preview(thumb, marked=False) or await stored_original(thumb)
    if not key:
        raise HTTPException(404, "Thumbnail not available", headers={"Cache-Control": "no-store"})
    return await send_stored_file(key, {
        # Kept by this browser only, and separately for each login.
        "Cache-Control": "private, max-age=86400",
        "Vary": "Authorization",
        "Content-Disposition": "inline",
        "X-Content-Type-Options": "nosniff",
    })


_background_tasks: set = set()


def run_in_background(coroutine) -> None:
    task = asyncio.get_running_loop().create_task(coroutine)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


async def make_small_copies(thumb: str) -> None:
    await ensure_premium_preview(thumb)
    await ensure_premium_preview(thumb, marked=False)


def premium_thumbnail_changed(asset: dict) -> None:
    _premium_thumbs["at"] = 0.0
    if asset.get("category") == "Premium" and asset.get("thumbnail_url"):
        run_in_background(make_small_copies(asset["thumbnail_url"]))


@app.on_event("startup")
async def warm_premium_previews():
    # Makes any missing previews quietly, so the first visitor doesn't wait for them.
    async def warm():
        await asyncio.sleep(15)
        docs = await db.assets.find(
            {"category": "Premium", "thumbnail_url": {"$nin": ["", None]}}, {"_id": 0, "thumbnail_url": 1}
        ).to_list(2000)
        for doc in docs:
            await make_small_copies(doc["thumbnail_url"])

    run_in_background(warm())


# Packs -----------------------------------------------------------------
@api_router.get("/packs", response_model=List[Pack])
async def list_packs(category: Optional[str] = None):
    q = {}
    if category:
        q["category"] = category
    docs = await db.packs.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)
    return docs


@api_router.post("/packs", response_model=Pack)
async def create_pack(payload: PackCreate, request: Request):
    await require_uploader(request)
    pack = Pack(**payload.model_dump())
    await db.packs.insert_one(pack.model_dump())
    return pack


@api_router.delete("/packs/{pack_id}")
async def delete_pack(pack_id: str, request: Request):
    await require_delete_access(request)
    await db.packs.delete_one({"id": pack_id})
    await db.assets.update_many({"pack_id": pack_id}, {"$set": {"pack_id": ""}})
    return {"ok": True}


# Custom categories -----------------------------------------------------
@api_router.get("/categories", response_model=List[CustomCategory])
async def list_categories(parent: Optional[str] = None):
    q = {}
    if parent:
        q["parent_category"] = parent
    docs = await db.custom_categories.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)
    return docs


@api_router.post("/categories", response_model=CustomCategory)
async def create_category(
    payload: CustomCategoryCreate, request: Request
):
    await require_uploader(request)
    cat = CustomCategory(**payload.model_dump())
    await db.custom_categories.insert_one(cat.model_dump())
    return cat


@api_router.delete("/categories/{cat_id}")
async def delete_category(cat_id: str, request: Request):
    await require_delete_access(request)
    await db.custom_categories.delete_one({"id": cat_id})
    return {"ok": True}


# DMCA + Suggestions ----------------------------------------------------
@api_router.post("/dmca", response_model=ContactSubmission)
async def submit_dmca(payload: ContactCreate, request: Request):
    enforce_rate_limit(request, "dmca", limit=3, window_seconds=300)
    if not dmca_email_configured():
        raise HTTPException(
            status_code=503,
            detail="DMCA email delivery is not configured yet. Please email EffectsAcademy2026@hotmail.com directly.",
        )
    sub = ContactSubmission(kind="dmca", **payload.model_dump())
    try:
        await asyncio.to_thread(_send_dmca_email, sub)
    except (OSError, smtplib.SMTPException):
        logging.exception("Unable to deliver DMCA notice %s", sub.id)
        raise HTTPException(
            status_code=502,
            detail="The notice could not be emailed. Please email EffectsAcademy2026@hotmail.com directly.",
        )
    await db.contact_submissions.insert_one(sub.model_dump())
    return sub


@api_router.post("/suggestions", response_model=ContactSubmission)
async def submit_suggestion(payload: SuggestionCreate, request: Request):
    enforce_rate_limit(request, "suggestions", limit=5, window_seconds=300)
    if not dmca_email_configured():
        raise HTTPException(status_code=503, detail="Suggestion email delivery is not configured yet.")
    sub = ContactSubmission(
        kind="suggestion",
        full_name="Anonymous",
        email="",
        **payload.model_dump(),
    )
    try:
        await asyncio.to_thread(_send_suggestion_email, sub)
    except (OSError, smtplib.SMTPException):
        logging.exception("Unable to deliver suggestion %s", sub.id)
        raise HTTPException(status_code=502, detail="The suggestion could not be emailed. Please try again.")
    await db.contact_submissions.insert_one(sub.model_dump())
    return sub


# AI Image Editor -------------------------------------------------------
@api_router.get("/ai-image/usage")
async def ai_image_usage(request: Request):
    user = await request_user(request, required=True)
    if user.get("role") not in {"Admin", "Uploader"}:
        user = await sync_user_from_stripe(user)
    return await ai_usage_for_user(user)


@api_router.get("/ai-image/storage", response_model=AiImageStorageResponse)
async def ai_image_storage(request: Request):
    user = await request_user(request, required=True)
    if user.get("role") not in {"Admin", "Uploader"}:
        user = await sync_user_from_stripe(user)
    if not has_premium_access(user):
        return {"available": False, "total_bytes": 0, "count": 0, "items": []}

    summary = await db.ai_image_generations.aggregate([
        {"$match": {"user_id": user["id"]}},
        {"$group": {"_id": "$user_id", "total_bytes": {"$sum": "$size_bytes"}, "count": {"$sum": 1}}},
    ]).to_list(1)
    stats = summary[0] if summary else {"total_bytes": 0, "count": 0}
    items = await db.ai_image_generations.find(
        {"user_id": user["id"]},
        {"_id": 0},
    ).sort("created_at", -1).to_list(30)
    return {
        "available": True,
        "total_bytes": int(stats.get("total_bytes", 0)),
        "count": int(stats.get("count", 0)),
        "items": items,
    }


@api_router.post("/ai-image/edit", response_model=AiImageEditResponse)
async def edit_ai_image(
    request: Request,
    image: UploadFile = File(...),
    replacement_text: str = Form(...),
    style_notes: str = Form(""),
):
    enforce_rate_limit(request, "ai-image", limit=20, window_seconds=300)
    user = await request_user(request, required=True)
    if user.get("role") not in {"Admin", "Uploader"}:
        user = await sync_user_from_stripe(user)
    if not FAL_KEY:
        raise HTTPException(status_code=503, detail="Fal Nano Banana image generation is not configured yet")

    usage = await ai_usage_for_user(user)
    if not usage.get("unlimited") and usage["remaining"] <= 0:
        raise HTTPException(
            status_code=429,
            detail=f"Monthly AI image limit reached. You can generate {usage['base_limit']} image edits per month. Upgrade to Premium for 30 monthly generations.",
        )

    content_type = (image.content_type or "").lower()
    allowed_types = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
    if content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Upload a PNG, JPG, JPEG, or WEBP image")

    image_bytes = await image.read(AI_IMAGE_MAX_BYTES + 1)
    if len(image_bytes) > AI_IMAGE_MAX_BYTES:
        raise HTTPException(status_code=413, detail=f"Image must be under {AI_IMAGE_MAX_BYTES // (1024 * 1024)}MB")
    _, upload_bytes, upload_content_type = prepare_fal_image_upload(
        image_bytes,
        content_type,
        image.filename or "image.png",
    )

    replacement_text = replacement_text.strip()
    style_notes = style_notes.strip()
    if not replacement_text:
        raise HTTPException(status_code=400, detail="Tell the AI what the text should say")
    if len(replacement_text) > 280:
        raise HTTPException(status_code=400, detail="Keep replacement text under 280 characters")
    if len(style_notes) > 700:
        raise HTTPException(status_code=400, detail="Keep style notes under 700 characters")

    prompt = (
        "Edit the uploaded image itself. Treat the uploaded image as the exact source design, not as inspiration for a new design. "
        "Make a minimal text-only edit unless the style notes explicitly require a tiny supporting color adjustment. "
        "Do not redesign the image. Do not change the canvas, crop, text size, text position, camera angle, layout, or composition. "
        "Do not add new objects, people, vehicles, scenery, landmarks, extra logos, or decorative elements. "
        "Keep the original background, lighting, shadows, colors, reflections, texture, glow, bevels, metallic finish, and graphic style as closely as possible. "
        "Replace the existing visible text according to the user's request, matching the original font style, letter thickness, perspective, material, bevel, texture, glow, and placement as closely as possible. "
        "If the user request says something like 'change X to Y' or 'replace X with Y', only put Y in the image. Do not write the whole instruction sentence. "
        "Remove the original text instead of keeping it. "
        f"User text edit request: {replacement_text}"
    )
    if style_notes:
        prompt += f"\nAdditional style instructions: {style_notes}"

    image_settings = ai_image_settings_for_user(user)

    def call_fal_image_edit():
        encoded_image = base64.b64encode(upload_bytes).decode("utf-8")
        image_data_url = f"data:{upload_content_type};base64,{encoded_image}"
        headers = {
            "Authorization": f"Key {FAL_KEY}",
            "Content-Type": "application/json",
        }
        fal_payload = {
            "prompt": prompt,
            "image_urls": [image_data_url],
            "num_images": 1,
            "aspect_ratio": FAL_IMAGE_ASPECT_RATIO,
            "output_format": FAL_IMAGE_OUTPUT_FORMAT,
            "safety_tolerance": str(FAL_IMAGE_SAFETY_TOLERANCE),
            "sync_mode": False,
            "limit_generations": True,
        }
        if image_settings.get("resolution"):
            fal_payload["resolution"] = image_settings["resolution"]
            fal_payload["system_prompt"] = (
                "You are an image text editing model. Preserve the uploaded reference image as closely as possible. "
                "Only change the requested visible text and keep the original design, layout, materials, lighting, and background."
            )

        response = requests.post(
            f"{FAL_QUEUE_BASE_URL}/{image_settings['model']}",
            headers=headers,
            json=fal_payload,
            timeout=60,
        )
        try:
            payload = response.json()
        except ValueError:
            payload = {}
        if response.status_code >= 400:
            raise HTTPException(status_code=502, detail=fal_error_message(payload))
        if payload.get("images"):
            return extract_fal_image_data(payload)

        status_url = payload.get("status_url")
        response_url = payload.get("response_url")
        if not status_url or not response_url:
            raise HTTPException(status_code=502, detail="Fal did not return a queue status URL")

        for _ in range(FAL_STATUS_MAX_POLLS):
            status_response = requests.get(status_url, headers=headers, timeout=30)
            try:
                status_payload = status_response.json()
            except ValueError:
                status_payload = {}
            if status_response.status_code >= 400:
                raise HTTPException(status_code=502, detail=fal_error_message(status_payload, "Fal status check failed"))
            status = status_payload.get("status", "")
            if status == "COMPLETED":
                break
            if status in {"FAILED", "ERROR"} or status_payload.get("error"):
                raise HTTPException(status_code=502, detail=fal_error_message(status_payload))
            time.sleep(FAL_STATUS_POLL_SECONDS)
        else:
            raise HTTPException(status_code=504, detail="Fal image edit is taking too long. Please try again.")

        result_response = requests.get(response_url, headers=headers, timeout=90)
        try:
            result_payload = result_response.json()
        except ValueError:
            result_payload = {}
        if result_response.status_code >= 400:
            raise HTTPException(status_code=502, detail=fal_error_message(result_payload, "Fal result fetch failed"))
        return extract_fal_image_data(result_payload)

    image_base64, output_mime_type = await asyncio.to_thread(call_fal_image_edit)

    record_id = f"{user['id']}:{usage['date']}"
    await db.ai_image_usage.update_one(
        {"id": record_id},
        {
            "$setOnInsert": {
                "id": record_id,
                "user_id": user["id"],
                "date": usage["date"],
                "period": usage["period"],
                "created_at": now_iso(),
            },
            "$inc": {"used": 1},
            "$set": {
                "role": user.get("role", "Viewer"),
                "premium_status": user.get("premium_status", "inactive"),
                "updated_at": now_iso(),
            },
        },
        upsert=True,
    )
    updated_usage = await ai_usage_for_user(user)
    storage_saved = False
    storage_item_id = None
    if has_premium_access(user):
        storage_item_id = str(uuid.uuid4())
        await db.ai_image_generations.insert_one({
            "id": storage_item_id,
            "user_id": user["id"],
            "user_email": user.get("email", ""),
            "image_base64": image_base64,
            "mime_type": output_mime_type,
            "replacement_text": replacement_text,
            "style_notes": style_notes,
            "image_provider": image_settings["provider"],
            "image_model": image_settings["model"],
            "image_tier": image_settings["tier"],
            "size_bytes": base64_size_bytes(image_base64),
            "created_at": now_iso(),
        })
        storage_saved = True

    return {
        "image_base64": image_base64,
        "mime_type": output_mime_type,
        "used": updated_usage["used"],
        "limit": updated_usage["limit"],
        "base_limit": updated_usage["base_limit"],
        "remaining": updated_usage["remaining"],
        "unlimited": updated_usage["unlimited"],
        "period": updated_usage["period"],
        "image_provider": image_settings["provider"],
        "image_model": image_settings["model"],
        "image_tier": image_settings["tier"],
        "storage_saved": storage_saved,
        "storage_item_id": storage_item_id,
    }


@api_router.get("/submissions", response_model=List[ContactSubmission])
async def list_submissions(
    request: Request, kind: Optional[str] = None
):
    await require_delete_access(request)
    q = {}
    if kind:
        q["kind"] = kind
    docs = await db.contact_submissions.find(q, {"_id": 0}).sort("created_at", -1).to_list(1000)
    return docs


# Stats -----------------------------------------------------------------
@api_router.get("/health")
async def health():
    await db.command("ping")
    return {
        "ok": True,
        "database": "connected",
        "object_storage": USE_OBJECT_STORAGE,
        "stripe": bool(STRIPE_SECRET_KEY),
        "smtp": dmca_email_configured(),
        "ai_image": bool(FAL_KEY),
        "fal_image": bool(FAL_KEY),
        "fal_image_free_model": FAL_IMAGE_FREE_MODEL,
        "fal_image_premium_model": FAL_IMAGE_PREMIUM_MODEL,
        "fal_image_output_format": FAL_IMAGE_OUTPUT_FORMAT,
        "fal_image_premium_resolution": FAL_IMAGE_PREMIUM_RESOLUTION,
        "fal_image_max_dimension": FAL_IMAGE_MAX_DIMENSION,
    }


@api_router.get("/stats")
async def stats():
    total = await db.assets.count_documents({})
    return {"total_assets": total}


@api_router.post("/analytics/visit")
async def track_visit(request: Request):
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid analytics payload")

    visitor_id = re.sub(r"[^a-zA-Z0-9:_-]", "", str(payload.get("visitor_id") or ""))[:80]
    if len(visitor_id) < 8:
        raise HTTPException(status_code=400, detail="Invalid visitor ID")

    path = str(payload.get("path") or "/").strip()[:240]
    if not path.startswith("/"):
        path = "/"

    user = await request_user(request)
    now_ts = time.time()
    today = utc_day_from_ts(now_ts)
    await db.analytics_visitors.update_one(
        {"visitor_id": visitor_id},
        {"$set": {
            "visitor_id": visitor_id,
            "last_seen": now_ts,
            "last_seen_iso": now_iso(),
            "last_path": path,
            "user_id": user.get("id", "") if user else "",
            "role": user.get("role", "Viewer") if user else "Viewer",
        }, "$setOnInsert": {"first_seen": now_ts}},
        upsert=True,
    )
    if not bool(payload.get("heartbeat")):
        await db.analytics_page_views.insert_one({
            "visitor_id": visitor_id,
            "user_id": user.get("id", "") if user else "",
            "path": path,
            "date": today,
            "timestamp": now_ts,
        })
    return {"ok": True}


@api_router.post("/moderator/premium-promotions")
async def create_premium_promotion(payload: PremiumPromotionCreate, request: Request):
    user = await require_delete_access(request)
    percent = int(payload.percent_off or 0)
    if percent < 1 or percent > 95:
        raise HTTPException(status_code=400, detail="Promotion percentage must be between 1 and 95")
    starts_at = parse_iso_datetime(payload.starts_at)
    ends_at = parse_iso_datetime(payload.ends_at)
    if not starts_at or not ends_at:
        raise HTTPException(status_code=400, detail="Promotion start and end dates are required")
    utc_now = datetime.now(timezone.utc)
    if starts_at > utc_now and (starts_at - utc_now).total_seconds() <= 10 * 60:
        starts_at = utc_now
    if ends_at <= starts_at:
        raise HTTPException(status_code=400, detail="Promotion end date must be after the start date")
    duration = payload.duration or "once"
    if duration not in {"once", "forever"}:
        raise HTTPException(status_code=400, detail="Promotion duration must be once or forever")
    now = now_iso()
    record = {
        "id": str(uuid.uuid4()),
        "name": (payload.name or "Premium promotion").strip()[:80] or "Premium promotion",
        "percent_off": percent,
        "starts_at": starts_at.isoformat(),
        "ends_at": ends_at.isoformat(),
        "duration": duration,
        "enabled": bool(payload.enabled),
        "created_by": user.get("email", ""),
        "created_at": now,
        "updated_at": now,
        "stripe_coupon_id": "",
    }
    await db.premium_promotions.insert_one(record)
    record.pop("_id", None)
    return record


@api_router.post("/moderator/premium-promotions/{promotion_id}/disable")
async def disable_premium_promotion(promotion_id: str, request: Request):
    await require_delete_access(request)
    result = await db.premium_promotions.update_one(
        {"id": promotion_id},
        {"$set": {"enabled": False, "updated_at": now_iso()}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Promotion not found")
    return {"ok": True}


@api_router.get("/moderator/stats")
async def moderator_stats(request: Request, days: int = 7):
    await require_delete_access(request)
    days = days if days in {7, 28, 90, 365} else 7
    dates = day_range(days)
    start_ts = time.time() - days * 86400

    page_views = await db.analytics_page_views.find(
        {"timestamp": {"$gte": start_ts}},
        {"_id": 0, "date": 1, "visitor_id": 1},
    ).to_list(25000)
    visitors_by_day = {date: set() for date in dates}
    page_views_by_day = {date: 0 for date in dates}
    for view in page_views:
        date = view.get("date")
        if date not in page_views_by_day:
            continue
        page_views_by_day[date] += 1
        visitor_id = view.get("visitor_id")
        if visitor_id:
            visitors_by_day[date].add(visitor_id)

    traffic = [
        {
            "date": date,
            "visitors": len(visitors_by_day[date]),
            "page_views": page_views_by_day[date],
        }
        for date in dates
    ]

    online_now = await db.analytics_visitors.count_documents({"last_seen": {"$gte": time.time() - 300}})
    stripe_subscription_stats = await direct_stripe_premium_stats()
    premium_active_users = int(stripe_subscription_stats.get("active") or 0)
    premium_trialing_users = int(stripe_subscription_stats.get("trialing") or 0)
    stripe_active_subscriptions = premium_active_users
    premium_monthly_revenue_cents = int(stripe_subscription_stats.get("monthly_revenue_cents") or 0)
    premium_revenue_currency = stripe_subscription_stats.get("currency") or PREMIUM_MONTHLY_CURRENCY
    stripe_premium_emails = stripe_subscription_stats.get("emails") or set()
    manual_premium_users = len([
        email
        for email in MANUAL_PREMIUM_EMAILS
        if not email_excluded_from_premium_stats(email) and email not in stripe_premium_emails
    ])

    premium_users = premium_active_users + premium_trialing_users + manual_premium_users
    asset_docs = await db.assets.find(
        {},
        {"_id": 0, "id": 1, "title": 1, "category": 1, "creator_tag": 1, "download_count": 1},
    ).to_list(5000)
    total_downloads = sum(int(asset.get("download_count") or 0) for asset in asset_docs)
    top_assets = sorted(asset_docs, key=lambda item: int(item.get("download_count") or 0), reverse=True)[:12]
    for asset in top_assets:
        asset["download_count"] = int(asset.get("download_count") or 0)
    promotions = await db.premium_promotions.find({}, {"_id": 0}).sort("created_at", -1).to_list(20)
    active_promo = await active_premium_promotion()

    return {
        "range_days": days,
        "summary": {
            "unique_visitors": len({view.get("visitor_id") for view in page_views if view.get("visitor_id")}),
            "page_views": len(page_views),
            "online_now": online_now,
            "premium_users": premium_users,
            "premium_active_users": premium_active_users,
            "premium_trialing_users": premium_trialing_users,
            "manual_premium_users": manual_premium_users,
            "stripe_active_subscriptions": stripe_active_subscriptions,
            "stripe_trialing_subscriptions": premium_trialing_users,
            "stripe_stats_configured": bool(stripe_subscription_stats.get("stripe_configured")),
            "stripe_stats_checked": bool(stripe_subscription_stats.get("stripe_checked")),
            "stripe_stats_error": stripe_subscription_stats.get("stripe_error", ""),
            "premium_monthly_revenue_cents": premium_monthly_revenue_cents,
            "premium_monthly_revenue_currency": premium_revenue_currency,
            "total_downloads": total_downloads,
            "total_assets": len(asset_docs),
        },
        "traffic": traffic,
        "top_assets": top_assets,
        "premium_promotions": promotions,
        "active_premium_promotion": public_premium_promotion(active_promo),
    }


@api_router.get("/distinct/creators")
async def distinct_creators():
    values = await db.assets.distinct("creator_tag", {"category": "Audios"})
    return [v for v in values if v]


@api_router.get("/distinct/shows")
async def distinct_shows():
    values = await db.assets.distinct("show_group", {"category": "Torrents"})
    return [v for v in values if v]


# Category Overrides (uploader-managed thumbnails + soft delete for shows/creators)
@api_router.get("/category-overrides", response_model=List[CategoryOverride])
async def list_category_overrides(kind: Optional[str] = None):
    q = {}
    if kind:
        q["kind"] = kind
    docs = await db.category_overrides.find(q, {"_id": 0}).to_list(500)
    return docs


@api_router.put("/category-overrides/{kind}/{name}", response_model=CategoryOverride)
async def upsert_category_override(
    kind: str,
    name: str,
    payload: CategoryOverrideUpsert,
    request: Request,
):
    await require_delete_access(request)
    if kind not in ("show", "creator"):
        raise HTTPException(400, "kind must be 'show' or 'creator'")
    target_name = (payload.new_name or name).strip()
    if not target_name:
        raise HTTPException(400, "Category name is required")
    if len(target_name) > 120:
        raise HTTPException(400, "Category name must be 120 characters or less")
    field_name = "creator_tag" if kind == "creator" else "show_group"
    if target_name != name:
        source_name = name.strip()
        source_name_pattern = f"^{re.escape(source_name)}$"
        await db.assets.update_many(
            {
                "category": "Audios" if kind == "creator" else "Torrents",
                "$or": [
                    {field_name: name},
                    {field_name: source_name},
                    {field_name: {"$regex": source_name_pattern, "$options": "i"}},
                ],
            },
            {"$set": {field_name: target_name, "updated_at": now_iso()}},
        )
        await db.category_overrides.delete_one({"kind": kind, "name": target_name})
        await db.category_overrides.update_one(
            {"kind": kind, "name": name},
            {"$set": {"name": target_name, "updated_at": now_iso()}},
        )
    existing = await db.category_overrides.find_one({"kind": kind, "name": target_name}, {"_id": 0})
    if existing:
        updates = {"updated_at": now_iso()}
        for k in ("image_url", "color_from", "color_to", "accent", "text_color", "blur_px", "deleted"):
            v = getattr(payload, k)
            if v is not None:
                updates[k] = v
        await db.category_overrides.update_one(
            {"kind": kind, "name": target_name}, {"$set": updates}
        )
        doc = await db.category_overrides.find_one(
            {"kind": kind, "name": target_name}, {"_id": 0}
        )
        return doc
    record = CategoryOverride(
        kind=kind,
        name=target_name,
        image_url=payload.image_url or "",
        color_from=payload.color_from or "",
        color_to=payload.color_to or "",
        accent=payload.accent or "",
        text_color=payload.text_color or "",
        blur_px=payload.blur_px,
        deleted=bool(payload.deleted) if payload.deleted is not None else False,
    )
    await db.category_overrides.insert_one(record.model_dump())
    return record


# Creator credits ---------------------------------------------------------
# Every creator named on an asset, with the link their name points to. Moderators set
# the links on the Stats page; a creator appears here as soon as an upload names them.
# Links live in their own collection, keyed by creator_key, so one link covers every
# spelling of a name and setting one never creates an audio pack.
async def creator_credit_rows() -> List[dict]:
    groups: dict = {}
    cursor = db.assets.find({"creator_tag": {"$nin": ["", None]}}, {"_id": 0, "creator_tag": 1, "category": 1})
    async for doc in cursor:
        name = (doc.get("creator_tag") or "").strip()
        key = creator_key(name)
        if not key:
            continue
        group = groups.setdefault(key, {"names": {}, "asset_count": 0, "audio_count": 0})
        group["names"][name] = group["names"].get(name, 0) + 1
        group["asset_count"] += 1
        if doc.get("category") == "Audios":
            group["audio_count"] += 1

    links: dict = {}
    async for doc in db.creator_credits.find({}, {"_id": 0}):
        if doc.get("credit_url"):
            links[doc.get("key", "")] = doc
    # Links saved before credits had their own collection.
    async for doc in db.category_overrides.find({"kind": "creator"}, {"_id": 0}):
        key = creator_key(doc.get("name"))
        if key and doc.get("credit_url") and key not in links:
            links[key] = {"key": key, "name": doc.get("name"), "credit_url": doc["credit_url"], "updated_at": doc.get("updated_at", "")}

    for key, doc in links.items():
        group = groups.setdefault(key, {"names": {}, "asset_count": 0, "audio_count": 0})
        group["names"].setdefault(doc.get("name") or key, 0)

    rows = []
    for key, group in groups.items():
        # The spelling used on the most assets is the one shown.
        names = sorted(group["names"], key=lambda value: (-group["names"][value], -len(value), value.lower()))
        link = links.get(key) or {}
        rows.append({
            "key": key,
            "name": names[0] if names else key,
            "names": names,
            "credit_url": link.get("credit_url") or "",
            "asset_count": group["asset_count"],
            "audio_count": group["audio_count"],
            "updated_at": link.get("updated_at") or "",
        })
    rows.sort(key=lambda row: row["name"].lower())
    return rows


@api_router.get("/creator-credits")
async def list_creator_credits():
    return await creator_credit_rows()


@api_router.put("/creator-credits/{name}")
async def update_creator_credit(name: str, payload: CreatorCreditUpdate, request: Request):
    await require_uploader(request)
    name = name.strip()
    key = creator_key(name)
    if not name or len(name) > 120 or not key:
        raise HTTPException(status_code=400, detail="Creator name is required")
    credit_url = normalize_credit_url(payload.credit_url)
    await db.creator_credits.update_one(
        {"key": key},
        {"$set": {"key": key, "name": name, "credit_url": credit_url, "updated_at": now_iso()}},
        upsert=True,
    )
    for row in await creator_credit_rows():
        if row["key"] == key:
            return row
    return {"key": key, "name": name, "names": [name], "credit_url": credit_url, "asset_count": 0, "audio_count": 0, "updated_at": now_iso()}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response


app.include_router(api_router)


@app.on_event("startup")
async def seed_local_catalog():
    if not USE_MOCK_DB or await db.assets.count_documents({}) > 0:
        return
    seed_path = ROOT_DIR / "local_seed.json"
    if not seed_path.exists():
        return
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    assets = seed.get("assets", [])
    if assets:
        await db.assets.insert_many(assets)
    if await db.assets.count_documents({"category": "Premium"}) == 0:
        await db.assets.insert_one(Asset(
            id="local-premium-demo",
            title="Premium Demo Pack",
            description="Local preview asset for testing Viewer locks and subscription access.",
            category="Premium",
            thumbnail_url="/api/uploads/00b77db849bf4baf8f62c9c3889c09b0.png",
            file_url="/api/uploads/premium-demo-pack.rar",
            original_filename="Effects-Academy-Premium-Demo.rar",
        ).model_dump())

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=[origin.strip() for origin in os.environ.get("CORS_ORIGINS", FRONTEND_URL).split(",") if origin.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
