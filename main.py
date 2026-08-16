"""
برنامج جدولة التغريدات - الواجهة الرئيسية
يدعم عدة حسابات تويتر، جدولة نصوص + صور/فيديو، واستيراد من JSON
"""
import json
import os
from datetime import datetime
from tkinter import filedialog, messagebox

import customtkinter as ctk

import database as db
from scheduler import TweetScheduler
from twitter_client import build_account_from_row

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

APP_TITLE = "مجدول التغريدات - Tweet Scheduler"


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1150x700")
        self.minsize(1000, 620)

        db.init_db()
        self.scheduler = TweetScheduler(on_log=self._on_scheduler_log)

        self._build_layout()
        self.scheduler.start()
        self._refresh_accounts_list()
        self._refresh_tweets_list()
        self._refresh_logs()

    # ---------------- Layout ----------------

    def _build_layout(self):
        self.tabview = ctk.CTkTabview(self, width=1100, height=660)
        self.tabview.pack(padx=20, pady=20, fill="both", expand=True)

        self.tab_accounts = self.tabview.add("👤 الحسابات")
        self.tab_tweets = self.tabview.add("🐦 التغريدات المجدولة")
        self.tab_new = self.tabview.add("➕ تغريدة جديدة")
        self.tab_import = self.tabview.add("📥 استيراد JSON")
        self.tab_logs = self.tabview.add("📋 السجل")

        self._build_accounts_tab()
        self._build_tweets_tab()
        self._build_new_tweet_tab()
        self._build_import_tab()
        self._build_logs_tab()

    # ---------------- Accounts Tab ----------------

    def _build_accounts_tab(self):
        tab = self.tab_accounts
        top = ctk.CTkFrame(tab, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=10)

        ctk.CTkLabel(top, text="إضافة / تعديل حساب تويتر", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w")

        form = ctk.CTkFrame(tab)
        form.pack(fill="x", padx=10, pady=10)

        self.acc_editing_id = None
        self.acc_name = ctk.CTkEntry(form, placeholder_text="اسم مميز للحساب (nickname)", width=300)
        self.acc_consumer_key = ctk.CTkEntry(form, placeholder_text="Consumer Key (API Key)", width=300)
        self.acc_consumer_secret = ctk.CTkEntry(form, placeholder_text="Consumer Secret", width=300, show="•")
        self.acc_access_token = ctk.CTkEntry(form, placeholder_text="Access Token", width=300)
        self.acc_access_secret = ctk.CTkEntry(form, placeholder_text="Access Token Secret", width=300, show="•")

        for i, w in enumerate([self.acc_name, self.acc_consumer_key, self.acc_consumer_secret,
                                self.acc_access_token, self.acc_access_secret]):
            w.grid(row=i // 2, column=i % 2, padx=8, pady=8, sticky="w")

        btns = ctk.CTkFrame(form, fg_color="transparent")
        btns.grid(row=3, column=0, columnspan=2, pady=10, sticky="w")
        ctk.CTkButton(btns, text="💾 حفظ الحساب", command=self._save_account, fg_color="#1DA1F2").pack(side="left", padx=5)
        ctk.CTkButton(btns, text="🧪 اختبار الاتصال", command=self._test_account, fg_color="#555").pack(side="left", padx=5)
        ctk.CTkButton(btns, text="🧹 مسح الحقول", command=self._clear_account_form, fg_color="#555").pack(side="left", padx=5)

        ctk.CTkLabel(tab, text="الحسابات المسجّلة", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=10, pady=(10, 0))
        self.accounts_scroll = ctk.CTkScrollableFrame(tab, height=280)
        self.accounts_scroll.pack(fill="both", expand=True, padx=10, pady=10)

    def _clear_account_form(self):
        self.acc_editing_id = None
        for w in [self.acc_name, self.acc_consumer_key, self.acc_consumer_secret,
                  self.acc_access_token, self.acc_access_secret]:
            w.delete(0, "end")

    def _save_account(self):
        name = self.acc_name.get().strip()
        ck = self.acc_consumer_key.get().strip()
        cs = self.acc_consumer_secret.get().strip()
        at = self.acc_access_token.get().strip()
        ats = self.acc_access_secret.get().strip()

        if not all([name, ck, cs, at, ats]):
            messagebox.showwarning(APP_TITLE, "الرجاء تعبئة جميع الحقول")
            return

        try:
            if self.acc_editing_id:
                db.update_account(self.acc_editing_id, name, ck, cs, at, ats)
                db.add_log(f"تم تعديل حساب '{name}'")
            else:
                db.add_account(name, ck, cs, at, ats)
                db.add_log(f"تمت إضافة حساب جديد '{name}'")
        except Exception as e:
            messagebox.showerror(APP_TITLE, f"تعذر حفظ الحساب: {e}")
            return

        self._clear_account_form()
        self._refresh_accounts_list()
        self._refresh_account_dropdown()

    def _test_account(self):
        ck = self.acc_consumer_key.get().strip()
        cs = self.acc_consumer_secret.get().strip()
        at = self.acc_access_token.get().strip()
        ats = self.acc_access_secret.get().strip()
        if not all([ck, cs, at, ats]):
            messagebox.showwarning(APP_TITLE, "أدخل كل المفاتيح أولاً لاختبار الاتصال")
            return
        try:
            from twitter_client import TwitterAccount
            acc = TwitterAccount(ck, cs, at, ats)
            me = acc.verify()
            messagebox.showinfo(APP_TITLE, f"الاتصال ناجح ✅\nالحساب: @{me.username}")
        except Exception as e:
            messagebox.showerror(APP_TITLE, f"فشل الاتصال ❌\n{e}")

    def _refresh_accounts_list(self):
        for w in self.accounts_scroll.winfo_children():
            w.destroy()

        accounts = db.get_accounts()
        if not accounts:
            ctk.CTkLabel(self.accounts_scroll, text="لا يوجد حسابات مضافة بعد").pack(pady=10)
            return

        for acc in accounts:
            row = ctk.CTkFrame(self.accounts_scroll)
            row.pack(fill="x", pady=4, padx=4)

            status = "🟢 مفعّل" if acc["active"] else "🔴 معطّل"
            ctk.CTkLabel(row, text=f"{acc['name']}   {status}", width=250, anchor="w").pack(side="left", padx=10)

            ctk.CTkButton(row, text="تعديل", width=70, command=lambda a=acc: self._edit_account(a)).pack(side="right", padx=4)
            ctk.CTkButton(row, text="حذف", width=70, fg_color="#8b1e1e",
                          command=lambda a=acc: self._delete_account(a)).pack(side="right", padx=4)
            toggle_text = "تعطيل" if acc["active"] else "تفعيل"
            ctk.CTkButton(row, text=toggle_text, width=70,
                          command=lambda a=acc: self._toggle_account(a)).pack(side="right", padx=4)

    def _edit_account(self, acc):
        self.acc_editing_id = acc["id"]
        self.acc_name.delete(0, "end"); self.acc_name.insert(0, acc["name"])
        self.acc_consumer_key.delete(0, "end"); self.acc_consumer_key.insert(0, acc["consumer_key"])
        self.acc_consumer_secret.delete(0, "end"); self.acc_consumer_secret.insert(0, acc["consumer_secret"])
        self.acc_access_token.delete(0, "end"); self.acc_access_token.insert(0, acc["access_token"])
        self.acc_access_secret.delete(0, "end"); self.acc_access_secret.insert(0, acc["access_token_secret"])
        self.tabview.set("👤 الحسابات")

    def _delete_account(self, acc):
        if messagebox.askyesno(APP_TITLE, f"تأكيد حذف الحساب '{acc['name']}'؟\nسيتم حذف كل تغريداته المجدولة أيضًا."):
            db.delete_account(acc["id"])
            db.add_log(f"تم حذف حساب '{acc['name']}'")
            self._refresh_accounts_list()
            self._refresh_account_dropdown()
            self._refresh_tweets_list()

    def _toggle_account(self, acc):
        db.toggle_account_active(acc["id"], not acc["active"])
        self._refresh_accounts_list()

    # ---------------- New Tweet Tab ----------------

    def _build_new_tweet_tab(self):
        tab = self.tab_new
        form = ctk.CTkFrame(tab)
        form.pack(fill="x", padx=10, pady=10)

        ctk.CTkLabel(form, text="الحساب:").grid(row=0, column=0, sticky="w", padx=8, pady=8)
        self.new_tweet_account = ctk.CTkOptionMenu(form, values=["لا يوجد حسابات"], width=300)
        self.new_tweet_account.grid(row=0, column=1, sticky="w", padx=8, pady=8)

        ctk.CTkLabel(form, text="نص التغريدة:").grid(row=1, column=0, sticky="nw", padx=8, pady=8)
        self.new_tweet_text = ctk.CTkTextbox(form, width=500, height=120)
        self.new_tweet_text.grid(row=1, column=1, sticky="w", padx=8, pady=8)

        ctk.CTkLabel(form, text="وقت النشر (YYYY-MM-DD HH:MM:SS):").grid(row=2, column=0, sticky="w", padx=8, pady=8)
        self.new_tweet_time = ctk.CTkEntry(form, width=300, placeholder_text="2026-07-25 14:30:00")
        self.new_tweet_time.grid(row=2, column=1, sticky="w", padx=8, pady=8)

        quick = ctk.CTkFrame(form, fg_color="transparent")
        quick.grid(row=3, column=1, sticky="w", padx=8, pady=(0, 8))
        ctk.CTkButton(quick, text="الآن", width=70, command=lambda: self._set_quick_time(0)).pack(side="left", padx=3)
        ctk.CTkButton(quick, text="+10 د", width=70, command=lambda: self._set_quick_time(10)).pack(side="left", padx=3)
        ctk.CTkButton(quick, text="+1 س", width=70, command=lambda: self._set_quick_time(60)).pack(side="left", padx=3)
        ctk.CTkButton(quick, text="+1 يوم", width=70, command=lambda: self._set_quick_time(1440)).pack(side="left", padx=3)

        ctk.CTkLabel(form, text="الوسائط (صور/فيديو):").grid(row=4, column=0, sticky="w", padx=8, pady=8)
        media_frame = ctk.CTkFrame(form, fg_color="transparent")
        media_frame.grid(row=4, column=1, sticky="w", padx=8, pady=8)
        self.new_tweet_media_label = ctk.CTkLabel(media_frame, text="لم يتم اختيار ملفات", width=300, anchor="w")
        self.new_tweet_media_label.pack(side="left", padx=(0, 8))
        ctk.CTkButton(media_frame, text="📎 إرفاق", width=90, command=self._pick_media).pack(side="left")
        self._new_tweet_media_paths = []

        ctk.CTkButton(form, text="📅 جدولة التغريدة", fg_color="#1DA1F2",
                      command=self._add_new_tweet).grid(row=5, column=1, sticky="w", padx=8, pady=15)

    def _set_quick_time(self, minutes_from_now):
        from datetime import timedelta
        t = datetime.now() + timedelta(minutes=minutes_from_now)
        self.new_tweet_time.delete(0, "end")
        self.new_tweet_time.insert(0, t.strftime("%Y-%m-%d %H:%M:%S"))

    def _pick_media(self):
        paths = filedialog.askopenfilenames(
            title="اختر صور أو فيديو",
            filetypes=[("Media Files", "*.jpg *.jpeg *.png *.gif *.mp4 *.mov"), ("All Files", "*.*")]
        )
        if paths:
            self._new_tweet_media_paths = list(paths)
            names = ", ".join(os.path.basename(p) for p in paths)
            self.new_tweet_media_label.configure(text=names[:60] + ("..." if len(names) > 60 else ""))

    def _refresh_account_dropdown(self):
        accounts = db.get_accounts()
        if accounts:
            names = [a["name"] for a in accounts]
            self.new_tweet_account.configure(values=names)
            self.new_tweet_account.set(names[0])
            self._account_name_to_id = {a["name"]: a["id"] for a in accounts}
        else:
            self.new_tweet_account.configure(values=["لا يوجد حسابات"])
            self.new_tweet_account.set("لا يوجد حسابات")
            self._account_name_to_id = {}

    def _add_new_tweet(self):
        acc_name = self.new_tweet_account.get()
        if acc_name not in getattr(self, "_account_name_to_id", {}):
            messagebox.showwarning(APP_TITLE, "أضف حسابًا أولاً من تبويب الحسابات")
            return

        text = self.new_tweet_text.get("1.0", "end").strip()
        time_str = self.new_tweet_time.get().strip()

        if not text:
            messagebox.showwarning(APP_TITLE, "لا يمكن أن يكون نص التغريدة فارغًا")
            return

        try:
            datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            messagebox.showwarning(APP_TITLE, "صيغة الوقت غير صحيحة. استخدم: YYYY-MM-DD HH:MM:SS")
            return

        account_id = self._account_name_to_id[acc_name]
        db.add_tweet(account_id, text, time_str, self._new_tweet_media_paths)
        db.add_log(f"تمت جدولة تغريدة جديدة على حساب '{acc_name}' بتاريخ {time_str}")

        self.new_tweet_text.delete("1.0", "end")
        self.new_tweet_time.delete(0, "end")
        self._new_tweet_media_paths = []
        self.new_tweet_media_label.configure(text="لم يتم اختيار ملفات")

        messagebox.showinfo(APP_TITLE, "تمت جدولة التغريدة بنجاح ✅")
        self._refresh_tweets_list()

    # ---------------- Tweets Tab ----------------

    def _build_tweets_tab(self):
        tab = self.tab_tweets
        top = ctk.CTkFrame(tab, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=10)

        ctk.CTkLabel(top, text="التغريدات المجدولة", font=ctk.CTkFont(size=16, weight="bold")).pack(side="left")
        ctk.CTkButton(top, text="🔄 تحديث", width=90, command=self._refresh_tweets_list).pack(side="right", padx=5)
        ctk.CTkButton(top, text="⚡ تحقق الآن", width=110, command=self._check_now).pack(side="right", padx=5)

        self.filter_var = ctk.StringVar(value="الكل")
        filter_menu = ctk.CTkOptionMenu(top, values=["الكل", "pending", "posted", "failed"],
                                         variable=self.filter_var, command=lambda _: self._refresh_tweets_list())
        filter_menu.pack(side="right", padx=5)

        self.tweets_scroll = ctk.CTkScrollableFrame(tab, height=560)
        self.tweets_scroll.pack(fill="both", expand=True, padx=10, pady=10)

    def _check_now(self):
        self.scheduler.run_once_now()
        self.after(1500, self._refresh_tweets_list)

    def _refresh_tweets_list(self):
        for w in self.tweets_scroll.winfo_children():
            w.destroy()

        filt = self.filter_var.get() if hasattr(self, "filter_var") else "الكل"
        status = None if filt == "الكل" else filt
        tweets = db.get_tweets(status=status)

        if not tweets:
            ctk.CTkLabel(self.tweets_scroll, text="لا توجد تغريدات").pack(pady=10)
            return

        status_colors = {"pending": "#c9a227", "posted": "#1DA1F2", "failed": "#c0392b"}
        status_labels = {"pending": "⏳ بانتظار النشر", "posted": "✅ منشورة", "failed": "❌ فشلت"}

        for tw in tweets:
            card = ctk.CTkFrame(self.tweets_scroll)
            card.pack(fill="x", pady=5, padx=4)

            header = ctk.CTkFrame(card, fg_color="transparent")
            header.pack(fill="x", padx=10, pady=(8, 0))
            ctk.CTkLabel(header, text=f"@{tw['account_name']}", font=ctk.CTkFont(weight="bold")).pack(side="left")
            ctk.CTkLabel(header, text=status_labels.get(tw["status"], tw["status"]),
                         text_color=status_colors.get(tw["status"], "#ccc")).pack(side="left", padx=10)
            ctk.CTkLabel(header, text=f"🕒 {tw['scheduled_time']}").pack(side="right")

            body = tw["text"]
            ctk.CTkLabel(card, text=body[:200], anchor="w", justify="left", wraplength=850).pack(fill="x", padx=10, pady=6)

            media_paths = json.loads(tw["media_paths"] or "[]")
            if media_paths:
                ctk.CTkLabel(card, text=f"📎 {len(media_paths)} ملف مرفق", text_color="#888").pack(anchor="w", padx=10)

            if tw["status"] == "failed" and tw.get("error_message"):
                ctk.CTkLabel(card, text=f"سبب الفشل: {tw['error_message']}", text_color="#c0392b",
                             wraplength=850, anchor="w").pack(fill="x", padx=10)

            footer = ctk.CTkFrame(card, fg_color="transparent")
            footer.pack(fill="x", padx=10, pady=(0, 8))
            if tw["status"] == "pending":
                ctk.CTkButton(footer, text="حذف", width=70, fg_color="#8b1e1e",
                              command=lambda t=tw: self._delete_tweet(t)).pack(side="right", padx=4)
            else:
                ctk.CTkButton(footer, text="حذف من السجل", width=110, fg_color="#555",
                              command=lambda t=tw: self._delete_tweet(t)).pack(side="right", padx=4)

    def _delete_tweet(self, tw):
        if messagebox.askyesno(APP_TITLE, "تأكيد الحذف؟"):
            db.delete_tweet(tw["id"])
            self._refresh_tweets_list()

    # ---------------- Import Tab ----------------

    def _build_import_tab(self):
        tab = self.tab_import
        info = ctk.CTkLabel(
            tab,
            justify="left",
            anchor="w",
            text=(
                "صيغة ملف JSON المطلوبة:\n\n"
                '[\n'
                '  {\n'
                '    "account": "اسم_الحساب_كما_سجلته",\n'
                '    "text": "نص التغريدة",\n'
                '    "scheduled_time": "2026-07-25 14:30:00",\n'
                '    "media": ["C:/path/image.jpg"]\n'
                '  },\n'
                '  ...\n'
                ']\n\n'
                "ملاحظة: قيمة \"account\" يجب أن تطابق اسم حساب مسجّل مسبقًا في تبويب الحسابات.\n"
                "حقل \"media\" اختياري ويمكن حذفه أو تركه فارغًا []."
            ),
            font=ctk.CTkFont(family="Consolas", size=13),
        )
        info.pack(anchor="w", padx=15, pady=15)

        btn_frame = ctk.CTkFrame(tab, fg_color="transparent")
        btn_frame.pack(anchor="w", padx=15, pady=5)
        ctk.CTkButton(btn_frame, text="📂 اختيار ملف JSON واستيراد", fg_color="#1DA1F2",
                      command=self._import_json).pack(side="left")
        ctk.CTkButton(btn_frame, text="💾 حفظ نموذج JSON فارغ", fg_color="#555",
                      command=self._save_sample_json).pack(side="left", padx=10)

        self.import_result = ctk.CTkTextbox(tab, height=380)
        self.import_result.pack(fill="both", expand=True, padx=15, pady=15)

    def _save_sample_json(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", initialfile="sample_tweets.json",
                                             filetypes=[("JSON", "*.json")])
        if not path:
            return
        sample = [
            {
                "account": "example_account",
                "text": "مثال على نص تغريدة مجدولة 🔥",
                "scheduled_time": "2026-07-25 14:30:00",
                "media": []
            }
        ]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(sample, f, ensure_ascii=False, indent=2)
        messagebox.showinfo(APP_TITLE, "تم حفظ النموذج ✅")

    def _import_json(self):
        path = filedialog.askopenfilename(filetypes=[("JSON Files", "*.json")])
        if not path:
            return

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            messagebox.showerror(APP_TITLE, f"تعذر قراءة الملف: {e}")
            return

        if not isinstance(data, list):
            messagebox.showerror(APP_TITLE, "يجب أن يكون الملف قائمة (list) من التغريدات")
            return

        imported, skipped = 0, []
        for i, item in enumerate(data):
            acc_name = item.get("account")
            text = item.get("text")
            sched = item.get("scheduled_time")
            media = item.get("media", [])

            account = db.get_account_by_name(acc_name) if acc_name else None
            if not account:
                skipped.append(f"[{i}] حساب غير موجود: {acc_name}")
                continue
            if not text or not sched:
                skipped.append(f"[{i}] بيانات ناقصة (text/scheduled_time)")
                continue
            try:
                datetime.strptime(sched, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                skipped.append(f"[{i}] صيغة تاريخ غير صحيحة: {sched}")
                continue

            db.add_tweet(account["id"], text, sched, media)
            imported += 1

        db.add_log(f"استيراد JSON: تم استيراد {imported} تغريدة، وتخطي {len(skipped)}")

        result_text = f"✅ تم استيراد {imported} تغريدة بنجاح\n"
        if skipped:
            result_text += f"⚠️ تم تخطي {len(skipped)} عنصر:\n" + "\n".join(skipped)
        self.import_result.delete("1.0", "end")
        self.import_result.insert("1.0", result_text)

        self._refresh_tweets_list()

    # ---------------- Logs Tab ----------------

    def _build_logs_tab(self):
        tab = self.tab_logs
        top = ctk.CTkFrame(tab, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=10)

        self.scheduler_status_label = ctk.CTkLabel(top, text="⏳ جاري التحقق من حالة المجدول...",
                                                     font=ctk.CTkFont(size=14, weight="bold"))
        self.scheduler_status_label.pack(side="left")

        ctk.CTkButton(top, text="▶️ تشغيل المجدول", width=130, command=self._start_scheduler).pack(side="right", padx=5)
        ctk.CTkButton(top, text="⏸️ إيقاف المجدول", width=130, command=self._stop_scheduler).pack(side="right", padx=5)
        ctk.CTkButton(top, text="🔄 تحديث السجل", width=110, command=self._refresh_logs).pack(side="right", padx=5)

        self.logs_box = ctk.CTkTextbox(tab, height=560, font=ctk.CTkFont(family="Consolas", size=12))
        self.logs_box.pack(fill="both", expand=True, padx=10, pady=10)
        self._update_scheduler_status_label()

    def _start_scheduler(self):
        self.scheduler.start()
        self._update_scheduler_status_label()

    def _stop_scheduler(self):
        self.scheduler.stop()
        self._update_scheduler_status_label()

    def _update_scheduler_status_label(self):
        if self.scheduler.is_running():
            self.scheduler_status_label.configure(text="🟢 المجدول يعمل الآن", text_color="#2ecc71")
        else:
            self.scheduler_status_label.configure(text="🔴 المجدول متوقف", text_color="#e74c3c")

    def _refresh_logs(self):
        logs = db.get_logs()
        self.logs_box.delete("1.0", "end")
        for log in logs:
            prefix = {"error": "❌", "success": "✅", "warning": "⚠️"}.get(log["level"], "ℹ️")
            self.logs_box.insert("end", f"{prefix} [{log['created_at']}] {log['message']}\n")

    def _on_scheduler_log(self, message, level):
        # يُستدعى من خيط الخلفية؛ نجدول التحديث في الخيط الرئيسي لتجنب مشاكل tkinter
        self.after(0, self._refresh_logs)
        self.after(0, self._refresh_tweets_list)


if __name__ == "__main__":
    app = App()
    app._refresh_account_dropdown()
    app.mainloop()
