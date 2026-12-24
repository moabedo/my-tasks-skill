# My tasks

A Claude skill that finds the tasks hidden in your WhatsApp, email and calendar, and keeps them on one private page. The page works in English and Arabic.

![The page in English, with example tasks](docs/page-en.png)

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

Then tell Claude: **"Set up my tasks"**.

## What you need
- A Claude app that can create artifacts with a database. For automatic updates, also scheduled tasks.
- For the follow-up messages: the Claude Duet app, on a paid Claude plan in a supported country.
- Your email and calendar connected to Claude. The skill checks each one and helps you connect what is missing. Meeting notes, Slack and task lists work too, if Claude has a connector for them.
- For WhatsApp: a Mac with WhatsApp for Mac. There is no Windows or phone-only version yet. For voice notes, Claude installs Whisper on that Mac if you agree (free, about 1.6 GB).

## Privacy
- Your tasks live in your own Claude account, and the page is set to be private to you.
- The skill is told never to send, change or delete a message.
- Claude reads the messages you give it access to. The WhatsApp files include what other people wrote to you, so choose where they are saved.
- Voice notes are transcribed on your Mac.

This project isn't made by or connected to WhatsApp, Meta, Google or Anthropic. The WhatsApp exporter reads a format that isn't documented and may stop working after an update.

<div dir="rtl">

## بالعربي

سكيل لـ Claude بتطلّع التاسكات المستخبية في الواتساب والإيميل والكالندر، وتحطها في صفحة واحدة خاصة بيك، بالعربي أو بالإنجليزي.

**التركيب:** [نزّل ملف الـ ZIP](https://github.com/moabedo/my-tasks-skill/releases/latest/download/my-tasks-skill.zip) وضيفه كـ skill من إعدادات Claude. بعدها قول لـ Claude: **"اعملي سيستم التاسكات"**.

**الخصوصية:** التاسكات في حسابك انت، والسكيل مابتبعتش ولا بتمسح أي رسالة. الواتساب محتاج ماك عليه WhatsApp.

![الصفحة بالعربي، بتاسكات للتوضيح](docs/page-ar.png)

</div>

## License
MIT
