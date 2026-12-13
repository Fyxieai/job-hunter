# Job Hunter

A Claude Code skill that interviews her once, finds remote jobs every morning, writes a tailored resume for each one, shows her the **real hourly pay** after childcare and commute, and fills out the applications she picks — all from the Claude app on her iPhone.

## How a day works

1. **8:00 am** the VM searches 6 remote boards for customer support jobs (Dynamite Jobs through the browser, plus Himalayas, Remotive, Jobicy, RemoteOK, We Work Remotely). It drops scams, senior/engineering roles and anything under her pay floor, writes a tailored resume PDF for each good match, and makes a numbered list.
2. **Auto-apply on** (she picks this in setup): it applies to up to 15 of them right away with the browser and marks each ✅ applied / ✋ needs you / ⏭ skipped.
   **Auto-apply off:** she says `apply to 1, 3, 5` and it submits after her yes.
3. She opens **Claude app → Code → Job Hunter** and says `what did you apply to today?`
4. Anything with a CAPTCHA or login comes back as a link for her to finish by hand.
5. Any time: `Nike offered me $15/hr, 40 hrs, 25 min drive — vs this $20/hr remote one?` → real numbers, straight answer.

## One-time setup (~20 min, from a laptop)

**1. Make the VM** (Google Cloud console → Compute Engine → Create instance)
- Machine: `e2-small` (2 GB RAM) in `us-central1` (Iowa; Dallas was out of disk capacity). About $15/month with its IP, paid from the $300 free-trial credits. The free-forever `e2-micro` in `us-central1` also works (installer adds swap), just slower: switch to it when the trial ends.
- Boot disk: the default Debian (12 or 13), 10 GB balanced disk.

**2. Copy this repo onto it and install**
```bash
gcloud compute ssh job-hunter
```
```bash
sudo apt-get update && sudo apt-get install -y git && git clone https://github.com/Fyxieai/job-hunter.git ~/job-hunter && bash ~/job-hunter/install.sh
```

**3. Log in to Claude on the VM** (needs her Pro or Max plan — Remote Control doesn't work with an API key)
```bash
cd ~/job-hunter-data && claude
```
Type `/login`, press `c` to copy the link, open it on a phone, sign in, paste the code back. `/exit`.

**4. Turn on Remote Control once** (answers two y/n prompts), then Ctrl+C:
```bash
cd ~/job-hunter-data && claude remote-control --name "Job Hunter"
```
**5. Test the morning run once** (after she's done her setup below, with auto-apply **off** for this first test) — the browser must show as connected and it must leave a `queue/<today>/README.md`:
```bash
claude mcp get playwright && cd ~/job-hunter-data && claude -p "/job-hunter run" --permission-mode dontAsk --allowedTools "Read,Write,Edit,Glob,WebFetch,Bash(python3 *),Bash(chromium *),Bash(mkdir *),Bash(date *),mcp__playwright" && ls queue/*/
```
**6. Start Remote Control for good** (also restarts itself after a reboot):
```bash
tmux new -d -s rc "cd ~/job-hunter-data && claude remote-control --name 'Job Hunter'"
```

## Her setup (on her iPhone, ~15 min)

1. Install the **Claude** app, sign in with the same account.
2. Tap **Code** → **Job Hunter** (green dot = online).
3. Type `/job-hunter setup` and answer the questions. That's it — the 8am run starts the next morning.

## Good to know

- **Auto-apply is her switch.** She turns it on or off in setup (or any time: "turn auto-apply off"). Anything unclear on a form gets left for her, never guessed.
- **Dynamite may need her signed in once.** Setup enters her email on Dynamite's sign-in page. If Dynamite emails a code, she pastes it in the chat and the browser stays signed in. If it wants a password instead, Dynamite jobs come to her as links to apply herself; the other 5 boards stay automatic.
- **It never makes things up.** Resumes only reword her real history. Unknown form questions get saved to `questions.md` for her to answer once.
- **The comparison rule is in plain sight** (bottom of `skills/job-hunter/SKILL.md`). It weighs real hourly pay, hours away from her kid, and her own "how much does being home matter" score — and still says when the in-person job wins on benefits or growth.
- **Her data never touches git.** Her profile and resumes live in `~/job-hunter-data/` on the VM, never in git.
- **Login expires** every so often. If the app shows Job Hunter offline: SSH in, `claude` → `/login`, then repeat step 6.
- LinkedIn / Indeed are left out on purpose: auto-applying there gets accounts banned.
- Logs: `~/job-hunter-data/run.log`. Test the morning run anytime: `cd ~/job-hunter-data && claude -p "/job-hunter run"`.
