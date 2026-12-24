# Importer: from messages to tasks

## Task document
Collection `tasks`, one document per task. Use a short stable id, such as `work-supplier-contract`.

| Field | Value |
|---|---|
| `t` | Title: starts with a verb, one line, in the person's language |
| `area` | A group id (`k` in `AREAS`) |
| `status` | `open`, `done` or `hidden` |
| `owner` | `claude` if Claude can do most of it (a draft, research, a follow-up text), else `me` |
| `src` | `whatsapp`, `email`, `meeting`, `calendar`, `tasks` or `other` |
| `who` | Who asked |
| `d` | The request and the context needed to act on it, in 1 to 3 sentences |
| `due` | `YYYY-MM-DD`, only when a date is stated or clearly implied |
| `rank` | Number, 1 is the most urgent in its group |
| `since` | ISO time of the message that asked |
| `today` | `true` only if the person put it in today |
| `sub` | Optional heading inside a group |
| `doneAt`, `doneBy`, `doneWhy` | Set when closing. `doneBy` is `source` when a message shows that it is done |

`meta/info` holds `updatedAt` (ISO), written at the end of each good run, and `lastRead`, the newest message time or file read per source.

## Each run
1. Read every document in `tasks`, whatever its status, and `meta/info`.
2. Read only what is newer than `lastRead`. If a source can't be read, leave its `lastRead` as it is and say so in the run's summary.
3. Look for two things: something a person asked of the owner, and something the owner promised. Skip news, greetings, group chatter aimed at someone else, and anything already answered later in the chat.
4. Compare each find with the existing tasks by meaning, not by wording:
   - An open task covers it: update `d`, `due` or `rank` if the message changes them.
   - A `done` or `hidden` task covers it: do nothing. Only a clearly new request makes a new task.
   - Nothing covers it: create the task.
5. Close an open task only when a message shows that it is finished. Write the proof in `doneWhy`. If you are unsure, leave it open.
6. Write with the document's current version, so that a tick the person made in the meantime is not overwritten.
7. Update `meta/info`.

Never delete a document, reopen a task, or change `today`.

## Where to look
- **Email:** the inbox and sent mail. Threads where the last message is from someone else and asks for something, and promises in the owner's own replies. Skip newsletters, receipts and automatic mail, except a payment or a deadline that needs action.
- **Calendar:** the past 7 days and the next 14. Invitations with no answer, things to prepare that the event names, and follow-ups promised in its notes. An ordinary meeting is not a task.
- **WhatsApp export:** every file newer than the last one read.
- **Meeting notes:** action items given to the owner.
- **Team chat and task lists:** mentions of the owner that ask for something, and open items assigned to them.

The same request often appears in two places, such as an email and a chat. Make one task and name both in `d`.

## First review (last 30 days)
Do the same over 30 days, archived chats included. List someone still waiting for an answer, a promise not kept, and money or a deadline at risk. For each one give who, what, the date and why it looks dropped. Show the list before you write anything.
