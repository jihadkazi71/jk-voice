"""Example corpus: realistic dictation sentences from the user's work.

Each case is (spoken_input, language, expected_clean_output). The test
suite runs the full pipeline (code-switch dictionary + corrections +
smart punctuation) over these, so the examples are regression tests,
not just documentation. See docs/examples.md.
"""
from __future__ import annotations

# The user's own two JK Voice dictations, exact transcripts.
TRANSCRIPT_1 = (
    "আচ্ছা আমি এই version-টা download করলাম download করার পরে ইনস্টল করছি "
    "ইনস্টল করার পরে দেখা গেছে যে আগে যে problem-টা ফেস করতেছিলাম যে "
    "voice টা download capture হইতেছে কিনা এটা বোঝার কোনো বয়স ছিল না "
    "এখনো নাই কিন্তু আগের থেকে একটা জিনিস ভালো হইতেছে সেটা হলো আগে "
    "যেমন voice আসতো না বা লেখাটা আসতো না এখন আসতেছে এখন জাস্ট তুই "
    "সুন্দর মতো এটার ইনস্ট্রাকশন দিয়ে দে যাতে ওই স্পাইকটা বা ওই যে "
    "ইন্ডিকেটরটা যাতে আসে যাতে বোঝা যায় যে voice টা capture হইতেছে "
    "ঠিক আছে। আরেকটা জিনিস ঠিক করা লাগবে সেটা হলো তোর পাঞ্চুয়েশন "
    "মার্ক বিরাম চিহ্ন এখানে সবগুলা যেমন আমি কোয়েশ্চেন করলেও দাঁড়িয়ে "
    "দিতেছে আমি দেখা গেছে যে centre center যাই বলি এটা দাঁড়িয়ে দিয়ে "
    "দিতেছে এটা এটা না করে প্রপার যাতে বিরাম চিহ্ন ব্যবহার হয় এই "
    "জিনিসটা এই skill টা ওইখানে add করে দেয় যাতে এটা নিয়ে কোনো "
    "বিড়ম্বনার শিকার না হইতে হয়।"
)
TRANSCRIPT_2 = (
    "ব্যবহার হলো যদি voice গুলো আর একটু ভালো করে সুন্দর করে capture "
    "করে জিনিসটা আরো সুন্দর লাগবে ঠিক আছে তুই অনেকগুলা কথাবার্তা বলে "
    "এক্সট্রাকশনে ad করে দিবি যাতে training-টা ভালো হয় ঠিক আছে যেমন "
    "আমি বললাম যে দাড়ি ইউজ করা হয় নাই এরকম ওইটা দাঁড়াইয়া ই করে "
    "দিছে এরপরে এরকম যে ব্যাপারগুলো আছে এই ছোটখাটো ব্যাপারগুলো যাতে "
    "ধরতে পারে এরকম করে দে"
)

EXAMPLES = [
    # -- dictation meta-talk: punctuation, indicator, capture --
    ("তুমি কি আজকে অফিসে যাবা", "bn", "তুমি কি আজকে office-এ যাবা?"),
    ("কেন মিটিংটা ক্যান্সেল হলো", "bn", "কেন meeting-টা cancel হলো?"),
    ("আমি আজকে মিটিংয়ে যাব", "bn", "আমি আজকে meeting-এ যাব।"),
    ("তুমি আসবা নাকি আমি যাব", "bn", "তুমি আসবা নাকি আমি যাব?"),
    ("দাঁড়াইয়া use করা হয় নাই", "bn", "দাঁড়ি use করা হয় নাই।"),
    ("সে দাঁড়াইয়া আছে", "bn", "সে দাঁড়াইয়া আছে।"),
    ("প্রশ্ন বোধক চিহ্নটা ঠিকমতো বসে নাই", "bn",
     "প্রশ্নবোধক চিহ্নটা ঠিকমতো বসে নাই।"),
    ("ইন্ডিকেটরটা আসতেছে না কেন", "bn", "indicator-টা আসছে না কেন?"),
    ("voice টা capture হইতেছে কিনা বুঝতেছি না", "bn",
     "voice-টা capture হচ্ছে কিনা বুঝছি না।"),
    ("স্পাইকটা দেখা যাইতেছে না", "bn", "spike-টা দেখা যাচ্ছে না।"),
    ("কম্বা আর দাঁড়ি ঠিকমতো বসাতে হবে", "bn",
     "কমা আর দাঁড়ি ঠিকমতো বসাতে হবে।"),
    ("বিরাম চিহ্ন ঠিকমতো ব্যবহার করতে হবে", "bn",
     "বিরামচিহ্ন ঠিকমতো ব্যবহার করতে হবে।"),
    ("তোমার বয়স কত", "bn", "তোমার বয়স কত?"),
    ("কী হয়েছে তোমার", "bn", "কী হয়েছে তোমার?"),
    ("কি সুন্দর একটা ভিডিও", "bn", "কি সুন্দর একটা video!"),
    ("আমি জানি না কি হবে", "bn", "আমি জানি না কী হবে।"),
    # -- agency / client work --
    ("ক্লায়েন্টের সাথে মিটিংটা কখন", "bn", "client-এর সাথে meeting-টা কখন?"),
    ("প্রজেক্ট রিপোর্টটা আজকে পাঠাতে হবে", "bn",
     "project report-টা আজকে পাঠাতে হবে।"),
    ("বাজেট কত রাখা হয়েছে এই ক্যাম্পেইনের জন্য", "bn",
     "budget কত রাখা হয়েছে এই campaign-এর জন্য?"),
    ("ওয়েবসাইটটা লাইভ হয়েছে কিনা চেক করো", "bn",
     "website-টা live হয়েছে কিনা check করো।"),
    ("ক্লায়েন্ট পেমেন্ট করেছে কিনা জানো", "bn",
     "client payment করেছে কিনা জানো?"),
    ("আমি কালকে অফিসে যাবো কিন্তু মিটিংটা অনলাইনে হবে", "bn",
     "আমি কালকে office-এ যাব, কিন্তু meeting-টা online-এ হবে।"),
    ("যখন ক্লায়েন্ট আসবে তখন আমাকে কল দিও", "bn",
     "যখন client আসবে, তখন আমাকে কল দিও।"),
    ("যদি বাজেট বাড়ে তাহলে আমরা আরো অ্যাড চালাব", "bn",
     "যদি budget বাড়ে, তাহলে আমরা আরো ad চালাব।"),
    ("সে বলল আমি কাল আসব", "bn", "সে বলল, \"আমি কাল আসব।\""),
    ("টিমের সবাইকে আপডেটটা জানিয়ে দাও", "bn",
     "team-এর সবাইকে update-টা জানিয়ে দাও।"),
    ("এই মাসে সেলস কত হয়েছে", "bn", "এই মাসে sales কত হয়েছে?"),
    ("ডেলিভারি কবে হবে জানতে চাই", "bn", "delivery কবে হবে জানতে চাই।"),
    # -- Facebook ads --
    ("ক্যাম্পেইনের বাজেট প্রতিদিন কত ডলার", "bn",
     "campaign-এর budget প্রতিদিন কত dollar?"),
    ("অ্যাডস থেকে আজকে কয়টা অর্ডার আসছে", "bn",
     "ads থেকে আজকে কয়টা order আসছে?"),
    ("টার্গেট অডিয়েন্স ঠিকমতো সেট করা হয়েছে তো", "bn",
     "target audience ঠিকমতো set করা হয়েছে তো?"),
    ("ভিডিওটা ফেসবুক পেজে আপলোড করে দাও", "bn",
     "video-টা Facebook page-এ upload করে দাও।"),
    ("ডিসকাউন্ট কত পারসেন্ট দেওয়া হবে", "bn",
     "discount কত পারসেন্ট দেওয়া হবে?"),
    ("প্রাইসটা ক্যাপশনে আগে লিখতে হবে", "bn",
     "price-টা caption-এ আগে লিখতে হবে।"),
    ("কাস্টমাররা কমেন্টে দাম জানতে চাইতেছে", "bn",
     "customer-রা comment-এ দাম জানতে চাচ্ছে।"),
    ("রিলটা ভাইরাল হয়েছে কিনা দেখো", "bn", "reel-টা viral হয়েছে কিনা দেখো।"),
    ("মেসেজের রিপ্লাই দিতে দেরি হইতেছে কেন", "bn",
     "message-এর reply দিতে দেরি হচ্ছে কেন?"),
    ("আজকে অ্যাড বন্ধ করে দিবা নাকি চালু রাখবা", "bn",
     "আজকে ad বন্ধ করে দিবা নাকি চালু রাখবা?"),
    # -- YouTube channel --
    ("আজকের ভিডিওটা আপলোড হয়েছে কিনা", "bn",
     "আজকের video-টা upload হয়েছে কিনা?"),
    ("থাম্বনেইলটা আরো সুন্দর করতে হবে", "bn",
     "thumbnail-টা আরো সুন্দর করতে হবে।"),
    ("সাবস্ক্রাইবার কত হয়েছে এখন", "bn", "subscriber কত হয়েছে এখন?"),
    ("টাইটেলে সুরার নাম থাকতে হবে", "bn", "title-এ সুরার নাম থাকতে হবে।"),
    ("ডেসক্রিপশনে লিংকটা দিয়ে দাও", "bn", "description-এ link-টা দিয়ে দাও।"),
    ("লাইভটা কখন শুরু হবে", "bn", "live-টা কখন শুরু হবে?"),
    ("কমেন্টে পিন করে দাও লিংকটা", "bn", "comment-এ pin করে দাও link-টা।"),
    ("ভিউ কম হইতেছে কেন বুঝতেছি না", "bn", "view কম হচ্ছে কেন বুঝছি না।"),
    ("মনিটাইজেশন কবে পাবো আমরা", "bn", "monetization কবে পাব আমরা?"),
    ("শর্টসগুলা প্রতিদিন পাঁচটা করে যাবে", "bn",
     "shorts-গুলো প্রতিদিন পাঁচটা করে যাবে।"),
    # -- English --
    ("what is the budget for this campaign", "en",
     "What is the budget for this campaign?"),
    ("the campaign is ready", "en", "The campaign is ready."),
    ("can you send the report today", "en",
     "Can you send the report today?"),
    ("please check the website and update the price", "en",
     "Please check the website and update the price."),
    ("if it rains we will stay home", "en",
     "If it rains, we will stay home."),
    ("the client wants a meeting tomorrow but the team is busy", "en",
     "The client wants a meeting tomorrow, but the team is busy."),
    ("how many orders came today", "en", "How many orders came today?"),
    ("wow this video went viral", "en", "Wow this video went viral!"),
    ("do the work first", "en", "Do the work first."),
    ("what i said was true", "en", "What I said was true."),
    # -- mixed commands / questions --
    ("settings-এ গিয়ে mic টা চেক করো", "bn",
     "settings-এ গিয়ে mic-টা check করো।"),
    ("নতুন version টা download করে install করো", "bn",
     "নতুন version-টা download করে install করো।"),
    ("setup file টা কোথায় রাখছো", "bn", "setup file-টা কোথায় রাখছো?"),
    ("hotkey টা কাজ করতেছে না কেন", "bn", "hotkey-টা কাজ করছে না কেন?"),
    ("আমি বলতেছি তুমি শুনতেছো না কেন", "bn",
     "আমি বলছি তুমি শুনছো না কেন?"),
    ("কালকে সকালে মিটিং আছে মনে আছে তো", "bn",
     "কালকে সকালে meeting আছে মনে আছে তো?"),
    ("বাহ কাজটা খুব সুন্দর হয়েছে", "bn", "বাহ কাজটা খুব সুন্দর হয়েছে!"),
    ("সাবধান এই ফাইলটা ডিলিট করো না", "bn",
     "সাবধান এই file-টা delete করো না!"),
    ("আমি ভাত এবং ডাল এবং মাছ খাব", "bn", "আমি ভাত, ডাল এবং মাছ খাব।"),
    ("তুমি যাবা তাই না", "bn", "তুমি যাবা তাই না?"),
    # -- v1.0.3 audit guards: fillers keep content --
    ("i like this design", "en", "I like this design."),
    ("do you know the price", "en", "Do you know the price?"),
    ("i mean what i say", "en", "I mean what I say."),
    ("it works, you know, really well", "en", "It works, really well."),
    ("এই শব্দের মানে কী", "bn", "এই শব্দের মানে কী?"),
    ("আসলে আমি আজকে যাব না", "bn", "আসলে আমি আজকে যাব না।"),
    ("মানে আমি আজকে অফিসে যাব", "bn", "আমি আজকে office-এ যাব।"),
    ("আচ্ছা আমি আজকে মিটিংয়ে যাব", "bn", "আমি আজকে meeting-এ যাব।"),
    # -- beard vs danda, brand repeats --
    ("দাড়ি কামাতে হবে আজকে", "bn", "দাড়ি কামাতে হবে আজকে।"),
    ("আমার দাড়ি বড় হয়ে গেছে", "bn", "আমার দাড়ি বড় হয়ে গেছে।"),
    ("দাড়ি use করা হয় নাই এখানে", "bn", "দাঁড়ি use করা হয় নাই এখানে।"),
    ("জমজম অফিসে মিটিং আছে", "bn", "Zam Zam office-এ meeting আছে।"),
    ("zam zam office is in dubai", "en", "Zam Zam office is in Dubai."),
    ("the sentence sentence is wrong", "en", "The sentence is wrong."),
    # -- spoken numbers --
    ("পাঁচ হাজার টাকা বাজেট রাখা হয়েছে", "bn",
     "5,000 টাকা budget রাখা হয়েছে।"),
    ("বিশ পারসেন্ট ছাড় দেওয়া হবে", "bn", "20% ছাড় দেওয়া হবে।"),
    ("ছাড় ২০ পারসেন্ট পর্যন্ত", "bn", "ছাড় 20% পর্যন্ত।"),
    ("five hundred taka is the price", "en", "500 taka is the price."),
    ("twenty percent discount today", "en", "20% discount today."),
    ("এক লাখ টাকা লাগবে", "bn", "100,000 টাকা লাগবে।"),
    ("দুই কোটি টাকার প্রজেক্ট", "bn", "20,000,000 টাকার project।"),
    ("মিটিং সাড়ে তিনটায় শুরু হবে", "bn", "meeting 3:30টায় শুরু হবে।"),
    ("পাঁচ জানুয়ারি মিটিং আছে", "bn", "৫ জানুয়ারি meeting আছে।"),
    ("একটা বই আর দুইটা কলম দাও", "bn", "একটা বই আর দুইটা কলম দাও।"),
    ("শূন্য এক সাত এক দুই তিন চার পাঁচ ছয় সাত আট", "bn", "01712345678।"),
    # -- proper nouns both modes --
    ("we met on monday in dhaka", "en", "We met on Monday in Dhaka."),
    ("আমি monday তে dhaka যাব", "bn", "আমি Monday-তে Dhaka যাব।"),
    ("send it on whatsapp today", "en", "Send it on WhatsApp today."),
    ("islamic life bangla চ্যানেলে ভিডিও যাবে", "bn",
     "Islamic Life Bangla channel-এ video যাবে।"),
    # -- suffix glue, multiword and plural --
    ("রেইনফল মিডিয়ার অফিসে যাব", "bn", "Rainfall Media-র office-এ যাব।"),
    ("ওয়েব সাইটটা আপডেট করো", "bn", "website-টা update করো।"),
    ("গুগল অ্যাডসে বাজেট বাড়াও", "bn", "Google Ads-এ budget বাড়াও।"),
    ("জে কে ভয়েসটা খুলে দেখো", "bn", "JK Voice-টা খুলে দেখো।"),
    ("ক্লায়েন্টদের মেসেজ পাঠাও", "bn", "client-দের message পাঠাও।"),
    ("কাস্টমাররা কমেন্ট করছে", "bn", "customer-রা comment করছে।"),
    ("আপলোডিং শেষ হলে জানাও", "bn", "uploading শেষ হলে জানাও।"),
    ("কলেজে যাব আজকে", "bn", "college-এ যাব আজকে।"),
    ("এআই দিয়ে এসইও পিক্সেল বসাও", "bn", "AI দিয়ে SEO pixel বসাও।"),
    ("মাছ কাটা হয়েছে কিনা দেখো", "bn", "মাছ কাটা হয়েছে কিনা দেখো।"),
    ("কাটা প্ল্যাটফর্মে রিল বানাব", "bn", "Kata platform-এ reel বানাব।"),
    ("রেইনফল হচ্ছে বাইরে", "bn", "রেইনফল হচ্ছে বাইরে।"),
    # -- punctuation guards --
    ("আমি জানি কেন সে আসে নাই", "bn", "আমি জানি কেন সে আসে নাই।"),
    ("কে জানে কী হবে কালকে", "bn", "কে জানে কী হবে কালকে।"),
    ("জানি না সে আসবে কিনা", "bn", "জানি না সে আসবে কিনা।"),
    ("who told you that", "en", "Who told you that?"),
    ("hello how are you", "en", "Hello, how are you?"),
    ("send the file okay", "en", "Send the file okay."),
    ("stop the recording now", "en", "Stop the recording now."),
    ("আমি ভাবছিলাম...", "bn", "আমি ভাবছিলাম…"),
    ("use e.g. facebook ads here", "en", "Use e.g. Facebook ads here."),
    # -- কি/কী, dialect, contractions, semantic guards --
    ("তুমি কি খাবা আজকে", "bn", "তুমি কি খাবা আজকে?"),
    ("কিভাবে যাবা তুমি", "bn", "কীভাবে যাবা তুমি?"),
    ("আমি যাইতাছি বাজারে", "bn", "আমি যাচ্ছি বাজারে।"),
    ("সে করতাছে কাজটা", "bn", "সে করছে কাজটা।"),
    ("আমি করুম কাজটা কালকে", "bn", "আমি করব কাজটা কালকে।"),
    ("lets go we cant wait", "en", "Let's go we can't wait."),
    ("thats a good idea", "en", "That's a good idea."),
    ("এই voice গুলো capture হচ্ছে না", "bn",
     "এই voice-টা capture হচ্ছে না।"),
    ("voice গুলো capture করে রাখো", "bn", "voice-গুলো capture করে রাখো।"),
    ("সব ঠিক আছে কিনা দেখে নাও", "bn", "সব ঠিক আছে কিনা দেখে নাও।"),
]
