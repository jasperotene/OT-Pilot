import time
from apscheduler.schedulers.background import BackgroundScheduler
from core.publishing_engine import check_scheduled_posts


def start_scheduler():

    scheduler = BackgroundScheduler()

    scheduler.add_job(
        check_scheduled_posts,
        trigger="interval",
        minutes=1,
        id="scheduled_post_checker",
        replace_existing=True
    )

    scheduler.start()

    print("\nOT Pilot background scheduler started.")
    print("Checking for scheduled posts every 1 minute.")
    print("Press CTRL+C to stop OT Pilot.\n")

    try:
        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        scheduler.shutdown()
        print("\nOT Pilot scheduler stopped.")


if __name__ == "__main__":
    start_scheduler()