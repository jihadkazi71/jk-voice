# JK Voice Context Correction Skill

Local rule engine in `app/corrections.py` plus the code-switch
dictionary in `app/codeswitch.py`. No cloud, no API key. The user's
work vocabulary is also passed to TinyASR as recognition context
before decoding (DOMAIN_CONTEXT_TERMS), so words are biased right
before they are fixed after.

## Context corrections (examples)

| Model wrote | Context | Output |
|---|---|---|
| দাঁড়াইয়া use করা হয় নাই | punctuation | দাঁড়ি use করা হয় নাই |
| সে দাঁড়াইয়া আছে | standing | সে দাঁড়াইয়া আছে (unchanged) |
| দাঁড়াইয়া লিখে দিয়েছে | quoting the error | দাঁড়াইয়া লিখে দিয়েছে (unchanged) |
| বোঝার কোনো বয়স ছিল না | understanding | বোঝার কোনো উপায় ছিল না |
| তোমার বয়স কত | age | তোমার বয়স কত? (unchanged) |
| ব্যবহার হলো যদি... | sentence start | ব্যাপার হলো যদি... |
| এক্সট্রাকশনে ad করে দিবি | adding examples | instruction-এ add করে দিবি |
| centre center যাই বলি | punctuation | sentence যাই বলি |
| দাঁড়িয়ে দিতেছে | punctuation | দাঁড়ি দিয়ে দিচ্ছে |
| voice টা download capture | spurious verb | voice-টা capture |
| প্রশ্ন বোধক / বিরাম চিহ্ন | terms | প্রশ্নবোধক / বিরামচিহ্ন |
| কম্বা আর দাঁড়ি | punctuation | কমা আর দাঁড়ি |

## English words in English script

ইন্ডিকেটর -> indicator, ক্যাপচার -> capture, ইনস্ট্রাকশন ->
instruction, স্পাইক -> spike, পাঞ্চুয়েশন -> punctuation,
কোয়েশ্চেন -> question, ফেস -> face, জাস্ট -> just, প্রপার -> proper,
ইউজ -> use, ক্যান্সেল -> cancel, plus the full code-switch dictionary
(meeting, client, project, campaign, thumbnail, upload, ...).
Bangla suffixes merge: voice টা -> voice-টা, indicator-টা.

## Standard written Bangla

যাবো -> যাব, করবো -> করব, বলতেছি -> বলছি, করতেছি -> করছি,
হইতেছে -> হচ্ছে, আসতেছে -> আসছে, দিতেছে -> দিচ্ছে,
করতেছিলাম -> করছিলাম, হইতে -> হতে, দিছে -> দিয়েছে,
অনেকগুলা -> অনেকগুলো. Quoted speech is never rewritten.
কি (question particle) vs কী (what): "কী হয়েছে", "তুমি কি যাবা".

## Capture quality

Adaptive mic gain for a quiet voice, noise-gated waveform spike,
silence trim (150ms padding kept), peak normalization and a wider
beam on the final pass. Streaming partial text is unchanged.
