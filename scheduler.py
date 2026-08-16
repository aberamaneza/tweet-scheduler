"""
المجدول - يشتغل بخيط منفصل بالخلفية
كل فترة (CHECK_INTERVAL ثانية) يفحص التغريدات المستحقة النشر (pending + وقتها حان)
وينشرها تلقائيًا على الحساب المرتبطة فيه، ثم يحدّث حالتها في قاعدة البيانات
"""
import threading
import time
import json

import database as db
from twitter_client import build_account_from_row

CHECK_INTERVAL_SECONDS = 20


class TweetScheduler:
    def __init__(self, on_log=None):
        self._thread = None
        self._running = False
        self.on_log = on_log  # callback(message, level) لتحديث الواجهة مباشرة

    def _log(self, message, level="info"):
        db.add_log(message, level)
        if self.on_log:
            try:
                self.on_log(message, level)
            except Exception:
                pass

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        self._log("تم تشغيل المجدول ✅", "success")

    def stop(self):
        self._running = False
        self._log("تم إيقاف المجدول ⏸️", "warning")

    def is_running(self):
        return self._running

    def _run_loop(self):
        while self._running:
            try:
                self._process_due_tweets()
            except Exception as e:
                self._log(f"خطأ غير متوقع في المجدول: {e}", "error")
            time.sleep(CHECK_INTERVAL_SECONDS)

    def _process_due_tweets(self):
        due = db.get_due_tweets()
        for row in due:
            tweet_id = row["tweet_id"]
            account_name = row.get("name", "?")
            try:
                account = build_account_from_row(row)
                media_paths = json.loads(row["media_paths"] or "[]")
                posted_id = account.post_tweet(row["text"], media_paths)
                db.mark_tweet_posted(tweet_id, posted_id)
                self._log(f"✅ نُشرت التغريدة #{tweet_id} على حساب '{account_name}' (id: {posted_id})", "success")
            except Exception as e:
                db.mark_tweet_failed(tweet_id, str(e))
                self._log(f"❌ فشل نشر التغريدة #{tweet_id} على حساب '{account_name}': {e}", "error")

    def run_once_now(self):
        """للتشغيل اليدوي الفوري (زر 'تحقق الآن' في الواجهة)"""
        threading.Thread(target=self._process_due_tweets, daemon=True).start()
