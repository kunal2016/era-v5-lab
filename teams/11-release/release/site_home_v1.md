# ERA V5 Lab: site home page (version 1)

**Date:** 29 Nov 2026
**Owner of this file:** Release
**Page:** the home page of lightning2.theschoolofai.in

The text between the horizontal lines below is the home page. The review record after it is for the pull request only.

---

# [name: waiting for TSAI]

**Release date:** [date: waiting for TSAI]

The ERA V5 lab of The School of AI (TSAI) builds and trains its own language model. Students of the lab work in
teams, and each team owns one part of the work. The work is in a public repository, so anyone can follow it.

## The model

The model is a mixture-of-experts language model. A token is a piece of text that the model reads or predicts, such
as part of a word or a punctuation mark. The model has many small parts, called experts, and uses only a few of them
for each token. The last part of the model is the KE2 output head, which scores each token as the next token. KE2 is
the lab team that tests its embedding method on the lab's tokenizer.

The exact size of the model is still open. Architecture proposes it, and TSAI decides it.

## How the lab built it

The lab cleans public text and builds a tokenizer that splits the text into pieces. Then it trains the model on that
text. It tests the model on public benchmarks, tunes it to chat, and makes smaller versions of it for serving. TSAI
approves each decision before the lab acts on it.

## On this site

- **Run report:** the technical report of the run. [link: waiting for Release, after TSAI approves each section]
- **Training dashboard:** the live dashboard of the training run. [link: waiting for Monitoring]
- **Evaluation tables:** the scores of each benchmark, for the full model and each smaller version.
  [link: waiting for Evaluation and Quantization, after TSAI approves the scores]
- **Model card:** what the model is for, how the lab made it, and what it gets wrong.
  [link: waiting for Release, after TSAI approves the card]
- **Downloads:** the model files on Hugging Face, and an entry for Ollama, a tool that runs a model on a computer.
  [link: waiting for Release and Quantization, after the files are uploaded and checked]
- **Run it on a laptop:** how to run the model on a laptop. [link: waiting for Quantization]
- **Progress:** a short post each week on what the lab did. [link: waiting for Release]
- **Code:** the work of every team, in the public lab repository: https://github.com/theschoolofai/era-v5-lab

## Who made it

The lab's teams made the model: Data A, Data B, Tokenizer, KE2, Architecture, Performance, Infrastructure,
Monitoring, Evaluation, Post-training, Quantization and Release. TSAI decides the licence of the model and what the
lab releases.

---

## Review record (remove this section before publishing)

This record is public, like the rest of the pull request. Put only public facts in it.

### Source of each statement

| Statement on the page | Source on main |
|---|---|
| Name of the model | [text: waiting for TSAI] |
| Release date | [text: waiting for TSAI] |
| The lab, its teams and its public repository (first paragraph) | `model_card/model_card_v0.md` (Overview); `launch/launch_announcement_v0.md` |
| A mixture-of-experts model; what a token is; experts, few used for each token | `model_card/model_card_v0.md` (Overview) |
| The KE2 output head, and what KE2 is | `model_card/model_card_v0.md` (Overview). The launch announcement's review record asks Architecture to confirm that the main run's settings use the head before the text is published. |
| The exact size is open; Architecture proposes it, TSAI decides it | `model_card/model_card_v0.md` (Overview) |
| How the lab built it | `launch/launch_announcement_v0.md` (What the lab does) |
| The pages of the site, what each shows, and when each is ready | `release/publish_plan.md` (The site) |
| Downloads on Hugging Face, and the Ollama entry | `release/publish_plan.md` (The site; Hugging Face uploads; The laptop run) |
| The public lab repository | `launch/launch_announcement_v0.md` (Follow the work) |
| The team names | `launch/launch_announcement_v0.md` (The teams) |
| TSAI decides the licence and what is released | `release/publish_plan.md` (Hugging Face uploads; first paragraph) |

The page leaves out the number of experts in the Overview. TSAI approves the page with the Overview, so the page waits
for that approval before it adds any number.

### Checklist

- [ ] `check_style.py --numbers` gives no errors
- [ ] No number that TSAI has not approved
- [ ] The text names teams only, and no person
- [ ] Nothing from the internal list in `public_internal.md`
- [ ] No `waiting for` placeholder left in the page text
- [ ] A team member commented on this pull request
- [ ] TSAI approved on: [DD Mon YYYY]
- [ ] Merged after TSAI approved
