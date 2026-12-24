# WhatsApp on a Mac

`scripts/wa_export.py` reads the local database of WhatsApp for Mac and writes plain text files. It uses only Python's standard library, doesn't use the network and never writes to WhatsApp's folder. It relies on a database format that WhatsApp doesn't document, so an app update can break it.

Tell the person before they start: the text files hold other people's messages. If the output folder is in Google Drive, they are uploaded to the person's own Drive. A local folder avoids that, but then a cloud scheduled task can't read them.

## Voice notes: install Whisper
Do this before the first export. Voice notes that were already exported are not transcribed later, unless the person runs the first export again.

Many requests come as voice notes, so recommend it. Explain that it is free, that it runs on their Mac so the audio never leaves it, and that it installs software and a model of about 1.6 GB. Install it after they say yes:
1. Check for Homebrew with `brew --version`. If it is missing, send the person to https://brew.sh to install it themselves.
2. `brew install whisper-cpp ffmpeg`
3. `mkdir -p ~/.my-tasks/models && curl -L -o ~/.my-tasks/models/ggml-large-v3-turbo.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin`
4. For one main language, set `MYTASKS_VOICE_LANG`, for example `ar`. The default detects it.

Without Whisper, everything else works and voice notes show as `[voice note 0:42]`. The first export takes longer with it: transcribing a month of voice notes can take a while.

## Set up
1. The person installs WhatsApp for Mac, links it to their phone and lets it sync.
2. Copy the script to `~/.my-tasks/wa_export.py`.
3. Run `python3 ~/.my-tasks/wa_export.py --first-run 30`. If macOS blocks it, the person allows the app that runs it in System Settings > Privacy & Security > Full Disk Access. Never change that setting for them.
4. Check that the files are in the output folder that the script printed. With Whisper, check that the printed line counts the transcribed voice notes.

## Every hour
Create a LaunchAgent in `~/Library/LaunchAgents/` with `StartInterval` 3600 that runs `/usr/bin/python3` with the script's full path. Set `MYTASKS_OUT` in its `EnvironmentVariables` if the person chose a folder. A background job needs its own permission: run it once with `launchctl kickstart` and read `~/.my-tasks/run.log`. If access was refused, the person allows the program that the job runs.

## Remove it
Unload and delete the LaunchAgent, then delete `~/.my-tasks` and the output folder after the person confirms.
