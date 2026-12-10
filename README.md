---
type: Dataset
title: "Jeff Kisling's Journal"
description: "Searchable database of every blog post Jeff Kisling has published since 2015, across nine blogs."
resource: https://kislingjeff-oss.github.io/JAKPublicBlogDatabase/
tags: [blog, writings, catalog]
status: stable
author: "Jeff Kisling"
generated: { by: process:llm-claude-opus-5-5/1, at: 2026-10-04T12:45:00Z }
sources:
  - id: catalog-post
    resource: https://activeobjection.substack.com/p/complete-catalog-of-my-writings
    title: "Complete catalog of my writings, on Active Objection"
    author: human:jkisling
    last_modified: 2026-07-30T00:00:00Z
  - id: channels
    resource: https://channelsintoknowledge.com/
    title: Channels Into Knowledge
    author: human:jkisling
  - id: autonomous-warfare
    resource: https://autonomous-warfare.com/
    title: Autonomous Warfare
    author: human:jkisling
---

# JAKPublicBlogDatabase

A database of all of my blog post writings since 2015, across 9 blogs.

Search it at <https://kislingjeff-oss.github.io/JAKPublicBlogDatabase/> by blog, by year, by tag, or with your own search words.

# Blogs

The nine blogs are described in [blogs/](blogs/index.md). The two active blogs, [Channels Into Knowledge](https://channelsintoknowledge.com/)[^channels] and [Autonomous Warfare](https://autonomous-warfare.com/),[^aw] are kept up to date automatically.

# How it is kept current

* `JAK_Writings_Data.js` holds the seven earlier blogs, 2015 to July 2026.
* `JAK_New_Writings.js` holds every post from the two active blogs, [Channels Into Knowledge](https://channelsintoknowledge.com/) and [Autonomous Warfare](https://autonomous-warfare.com/). It is rebuilt by `scripts/update_channels.py`, which a scheduled GitHub Action (`.github/workflows/update-channels.yml`) runs every six hours. New posts appear in the catalog within a few hours of publishing, and each addition is recorded in [log.md](log.md).
* Some articles were copied from one blog to another. The catalog shows each article once, keeping the most recent copy (on a tie, the one on the newer blog) and linking the others under "Also published at". Reposts within the same blog are kept. The rule is in `find_duplicates` in `scripts/update_channels.py`, and it is re-applied on every run, so future copies are handled too.
* `desk/index.html` is the Journal Research Desk, at <https://kislingjeff-oss.github.io/JAKPublicBlogDatabase/desk/> (short link <https://tinyurl.com/Journal-Research-Desk>). It is one self-contained page with eight tabs: **Search** (words, years, tags, blogs, youth-group age), **Selected & Export** (copy or download a reading list as rich text, Markdown, plain text or CSV, every item with a working link), **Browse** (the blogs and the most-used tags), **Verified Facts** (the 501 checked facts in `facts/`, by topic), **Ten Years of Stories** (a month-by-month timeline of every post, each paired with the closest verified event), **Age Ranges**, **Student Guide** (how to use the desk, with screenshots; the Word version is `desk/Journal-Research-Desk-Student-Guide.docx`) and **About**. The page is built from `desk/template.html`, whose `__DATA__` placeholder is filled with the post data; the verified facts and the student guide are part of the template. Every day at 5:41 am Central, `.github/workflows/update-desk.yml` runs `scripts/update_desk.py`, which adds new posts from [Channels Into Knowledge](https://channelsintoknowledge.com/) and [Autonomous Warfare](https://autonomous-warfare.com/) and updates edited or removed ones. Posts from the other seven blogs stay as they are. A new active blog is added by listing it in `LIVE_BLOGS` in `scripts/update_desk.py` and `SITES` in `scripts/update_channels.py`. When a new post is a copy of an article from another blog, the older copy is linked from the new post instead of listed twice. It commits only when something changed, and leaves a blog's posts as they are if that blog cannot be read. Each post also gets a suggested youth-group age range from `scripts/age_rating.py`, based on reading level and mature themes; new posts are rated the same way.
* `facts/` holds Verified Facts: 501 key historical facts from the posts in 12 topics, each checked against an outside source and linked to it and to the posts that state it. Browse them by topic at <https://kislingjeff-oss.github.io/JAKPublicBlogDatabase/facts/>, or read the Markdown files in [facts/](facts/index.md).
* The repository is an [Open Knowledge Format](https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md) v0.2 bundle. `scripts/okf_validate.py` checks it on every run.

[^channels]: Channels Into Knowledge
[^aw]: Autonomous Warfare
