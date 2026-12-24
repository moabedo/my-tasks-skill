# My tasks

**Stop losing the things people asked you for.**

Requests reach you in WhatsApp chats, voice notes, emails and meetings. You say "I'll send it tomorrow", and then it's gone.

This Claude skill reads those places for you, pulls out what you owe people, and keeps it on one private page: who asked, what they want, and what's late. In English and Arabic.

![The page in English, with example tasks](docs/page-en.png)

## Try it first: the 5-minute review
No setup, no Mac. After you install the skill:
1. On your phone, export up to 3 WhatsApp chats without media (Export chat).
2. Attach them in a Claude chat and ask: **"What did I drop?"**

You get a short list: what you owe, who is waiting, and the message that proves it. If it's useful, set up the page.

## What it does
- Finds what people asked of you and what you promised, archived chats included
- Reviews your last 30 days and lists what you may have dropped
- Shows one column per area of your life, with deadlines, overdue, today and new filters
- Marks the tasks that Claude can start for you
- Follows up with you during the day through Claude Duet: what's overdue, what to start with, what you finished
- Counts what you finished this week and this month

## Install
**Claude app:** [download the skill ZIP](https://github.com/moabedo/my-tasks-skill/releases/latest/download/my-tasks-skill.zip) and add it as a skill in your Claude settings.

**Claude Code:**
```bash
git clone https://github.com/moabedo/my-tasks-skill.git
cp -R my-tasks-skill/my-tasks ~/.claude/skills/
```

Then attach an exported chat and ask **"What did I drop?"**, or tell Claude **"Set up my tasks"**.

## What you need
For the 5-minute review: only a Claude app that can read files you attach. For the page and automatic updates:
- A Claude app that can create artifacts with a database. For automatic updates, also scheduled tasks.
- For the follow-up messages: the Claude Duet app, on a paid Claude plan in a supported country.
- Your email and calendar connected to Claude. The skill checks each one and helps you connect what is missing. Meeting notes, Slack and task lists work too, if Claude has a connector for them.
- For automatic WhatsApp updates: a Mac with WhatsApp for Mac. On Windows or with only a phone, use the 5-minute review. For voice notes, Claude installs Whisper on that Mac if you agree (free, about 1.6 GB).

## Privacy
- Your tasks live in your own Claude account, and the page is set to be private to you.
- The skill is told never to send, change or delete a message.
- Claude reads the messages you give it access to. The WhatsApp files include what other people wrote to you, so choose where they are saved.
- In the 5-minute review, the chats you attach are uploaded to Claude, including what other people wrote.
- Voice notes are transcribed on your Mac.

This project isn't made by or connected to WhatsApp, Meta, Google or Anthropic. The WhatsApp exporter reads a format that isn't documented and may stop working after an update.

<div dir="rtl">

## بالعربي

**لو شغلك متفرق بين الواتساب والإيميلات والميتنجز، وبتوعد الناس بحاجات وتنساها، دي معمولة ليك.**

سكيل لـ Claude بتقرا الأماكن دي وتطلّعلك منها اللي مطلوب منك: مين طلب، عايز إيه، وإيه اللي متأخر. وكله في صفحة واحدة خاصة بيك، بالعربي أو بالإنجليزي.

**جرّبها الأول في ٥ دقايق:** من غير سيستم ومن غير ماك. بعد ما تركّب السكيل، اعمل Export لحد ٣ شاتات واتساب من موبايلك من غير ميديا، ارفعهم في شات مع Claude واسأله: **"أنا ناسي إيه؟"**. هيطلّعلك اللي عليك، ومين مستنيك، والرسالة اللي بتثبت ده.

**التركيب:** [نزّل ملف الـ ZIP](https://github.com/moabedo/my-tasks-skill/releases/latest/download/my-tasks-skill.zip) وضيفه كـ skill من إعدادات Claude. بعدها قول لـ Claude: **"اعملي سيستم التاسكات"**.

**الخصوصية:** التاسكات في حسابك انت، والسكيل مابتبعتش ولا بتمسح أي رسالة. الشاتات اللي بترفعها بتوصل لـ Claude، وفيها كلام ناس تانية. تحديث الواتساب لوحده محتاج ماك عليه WhatsApp.

![الصفحة بالعربي، بتاسكات للتوضيح](docs/page-ar.png)

</div>

## License
MIT
