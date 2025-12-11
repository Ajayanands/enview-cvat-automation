import os
import time
import logging
import random
from PIL import Image
from cvat_sdk import Client
from cvat_sdk.api_client import models
from cvat_sdk.core.proxies.tasks import ResourceType

# --- 1. CONFIGURATION ---
CVAT_URL = "http://localhost:8080"
CVAT_USER = "Ajayanands"
CVAT_PASS = "Ajay1207@"

# Hardcoded Labels
LABELS = [
    {"name": "car", "attributes": []},
    {"name": "person", "attributes": []},
    {"name": "truck", "attributes": []}
]

# Setup Logging
logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

# --- 2. MOCK DATABASE ---
def get_uuids_from_postgres():
    logger.info("🔌 Connecting to Postgres (Mock)...")
    return ["event_550e8400-e29b", "event_7d444840-9dc0"]

# --- 3. MOCK DOWNLOAD ---
def download_image_from_s3(uuid):
    filename = f"{uuid}.jpg"
    if not os.path.exists(filename):
        logger.info(f"⬇️  Downloading image for {uuid}...")
        color = (random.randint(0,100), random.randint(0,100), random.randint(100,255))
        img = Image.new('RGB', (1920, 1080), color=color)
        img.save(filename)
    return filename

# --- 4. NOTIFICATION ---
def send_notification(uuid, status):
    logger.info(f"📧 NOTIFICATION SENT: {uuid} -> {status}")

# --- 5. MAIN LOGIC ---
def run_daily_job():
    print(f"\n🚀 STARTING DAILY JOB: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")

    events = get_uuids_from_postgres()

    try:
        with Client(CVAT_URL) as client:
            logger.info(f"🔑 Logging in as '{CVAT_USER}'...")
            client.login((CVAT_USER, CVAT_PASS))
            logger.info("✅ Login Successful!")

            logger.info("📋 Fetching existing tasks...")
            all_tasks = client.tasks.list()

            for uuid in events:
                try:
                    task_name = f"Review_Task_{uuid}"

                    # Idempotency Check
                    target_task = None
                    for t in all_tasks:
                        if t.name == task_name:
                            target_task = t
                            break

                    if target_task:
                        logger.info(f"⚠️  Task exists for {uuid} (ID: {target_task.id}). Preserving previous annotations.")
                        send_notification(uuid, "SKIPPED - Already Exists")
                    else:
                        logger.info(f"🆕 New UUID found: {uuid}. Creating CVAT Task...")
                        local_image = download_image_from_s3(uuid)

                        # 1. Create Task
                        task_spec = models.TaskWriteRequest(
                            name=task_name,
                            labels=[models.PatchedLabelRequest(**l) for l in LABELS],
                        )
                        task = client.tasks.create(task_spec)

                        # 2. Upload Image (FIXED: Removed 'image_quality')
                        logger.info(f"   📤 Uploading image to Task {task.id}...")

                        task.upload_data(
                            resources=[local_image],
                            resource_type=ResourceType.LOCAL,
                            # image_quality=70  <-- REMOVED THIS ARGUMENT
                        )

                        logger.info(f"✅ Created Task ID: {task.id}")
                        send_notification(uuid, "CREATED - Ready for Labeling")

                except Exception as inner_e:
                    logger.error(f"❌ Error processing {uuid}: {inner_e}")

    except Exception as e:
        logger.error(f"❌ Critical Login Error: {e}")

if __name__ == "__main__":
    run_daily_job()