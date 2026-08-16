"""
طبقة الاتصال بتويتر (X)
تستخدم:
- tweepy.Client (API v2) لإرسال التغريدة نفسها
- tweepy.API (v1.1) لرفع الوسائط (صور/فيديو/GIF) لأن v2 لسا ما يدعم رفع الميديا مباشرة
"""
import tweepy
import mimetypes


class TwitterAccount:
    """يمثل اتصال بحساب تويتر واحد باستخدام مفاتيحه الخاصة"""

    def __init__(self, consumer_key, consumer_secret, access_token, access_token_secret):
        self.consumer_key = consumer_key
        self.consumer_secret = consumer_secret
        self.access_token = access_token
        self.access_token_secret = access_token_secret

        # عميل v2 لإرسال التغريدات
        self.client = tweepy.Client(
            consumer_key=consumer_key,
            consumer_secret=consumer_secret,
            access_token=access_token,
            access_token_secret=access_token_secret,
        )

        # عميل v1.1 لرفع الوسائط
        auth = tweepy.OAuth1UserHandler(
            consumer_key, consumer_secret, access_token, access_token_secret
        )
        self.api_v1 = tweepy.API(auth)

    def verify(self):
        """يتأكد أن المفاتيح صحيحة ويرجع بيانات الحساب"""
        me = self.client.get_me()
        return me.data

    def upload_media(self, file_paths):
        """يرفع الملفات (صور/فيديو/GIF) ويرجع قائمة media_ids"""
        media_ids = []
        for path in file_paths:
            mime, _ = mimetypes.guess_type(path)
            is_video = mime and mime.startswith("video")
            if is_video:
                media = self.api_v1.media_upload(filename=path, media_category="tweet_video", chunked=True)
            else:
                media = self.api_v1.media_upload(filename=path)
            media_ids.append(media.media_id)
        return media_ids

    def post_tweet(self, text, media_paths=None):
        """ينشر تغريدة نصية، مع صور/فيديو اختياريًا. يرجع معرف التغريدة المنشورة"""
        media_ids = None
        if media_paths:
            media_ids = self.upload_media(media_paths)

        if media_ids:
            response = self.client.create_tweet(text=text, media_ids=media_ids)
        else:
            response = self.client.create_tweet(text=text)

        return response.data["id"]


def build_account_from_row(account_row):
    """يبني TwitterAccount من صف قاعدة بيانات (dict فيه مفاتيح الحساب)"""
    return TwitterAccount(
        consumer_key=account_row["consumer_key"],
        consumer_secret=account_row["consumer_secret"],
        access_token=account_row["access_token"],
        access_token_secret=account_row["access_token_secret"],
    )
