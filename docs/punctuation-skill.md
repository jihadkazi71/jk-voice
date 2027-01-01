# JK Voice Smart Punctuation Skill (বিরামচিহ্ন)

Local rule engine in `app/punctuation.py`. No cloud, no API key.
Settings-e "Smart punctuation" toggle default ON.

## Rules

- **Question -> ?** Bangla interrogatives: কি, কী, কেন, কখন, কবে,
  কোথায়, কে, কারা, কাকে, কার, কোন, কোনটা, কত, কয়টা, কেমন, কীভাবে,
  নাকি. Endings: নাকি, তাই না, ঠিক না, কি না, কিনা, তো.
  Example: "তুমি কি আজকে অফিসে যাবা" -> "তুমি কি আজকে office-এ যাবা?"
- **Statement -> । (Bangla) / . (English).**
  Example: "আমি আজকে মিটিংয়ে যাব" -> "আমি আজকে meeting-এ যাব।"
- **English question -> ?** Wh-start (what/why/when/where/who/which/how),
  auxiliary start (is/are/do/does/did/can/could/will/would/should/
  have/has + subject), tag questions (right, isn't it, don't you).
  Guards: "do the work" is a command, "what I said was true" is a
  statement.
- **Exclamation -> !** Sparingly: বাহ, অসাধারণ, সাবধান, খবরদার,
  কি সুন্দর, wow, amazing, what a ...
- **False-positive guards:** "আমি জানি না কি হবে।" (embedded),
  "view কম হচ্ছে কেন বুঝছি না।", "delivery কবে হবে জানতে চাই।",
  কোনো/কেননা/কখনো are not question words.
- **Commas:** before কিন্তু, তবে, অথবা, কারণ, যাতে (after a verb
  clause), যখন...তখন, যদি...তাহলে, but, because, so; lists with
  repeated এবং/and ("ভাত, ডাল এবং মাছ"); introductory if/when clause
  ("If it rains, we will stay home."); after কিনা clause.
  No comma before a single এবং/and.
- **Sentence segmentation:** word timestamp gaps from TinyASR
  (0.8s+ = new sentence, 0.35-0.8s = comma), long run-on dictation
  splits at topic markers (কিন্তু, এখন, আরেকটা, এরপরে, যেমন after
  হয়/বললাম), each segment gets its own correct terminal mark.
- **Existing marks:** a correct ? or ! from ASR is kept; a wrong
  danda on a question becomes ?.
- **Reported speech:** সে বলল আমি কাল আসব -> সে বলল, "আমি কাল আসব।"
- **Numbers:** 50 percent -> 50%, spacing fixed around %.

Full example table: docs/examples.md. Tests: tests/test_app.py
punctuation cases + 128-case corpus in app/examples.py.
