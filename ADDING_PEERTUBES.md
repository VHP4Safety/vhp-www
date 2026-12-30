# Adding PeerTube videos

The [videos page](https://www.vhp4safety.nl/explore/videos/) shows our videos, newest first.
New videos are published on [our PeerTube account](https://video.edu.nl/a/vhp4safety/videos), and a small script turns them into pages of this website.
Each video becomes one file in [`content/explore/videos/`](content/explore/videos/).
The video itself stays on PeerTube; the page only embeds the player.

You need a copy of this repository on your own computer and Python 3 (nothing else to install). You do not need a PeerTube login.
See [CONTRIBUTING.md](CONTRIBUTING.md) for the general workflow.

## Steps

1. **Publish the video on PeerTube** with the privacy setting *Public*, and give it a clear title, a description and a thumbnail: these are what the website will show.
2. **Run the script** in the repository folder:

   ```sh
   python3 tools/update_videos.py --dry    # shows what would be added
   python3 tools/update_videos.py          # adds the new videos
   ```

   For each new video it writes `content/explore/videos/<title>.html` and saves the thumbnail in `static/img/videos/`.
   Videos that are already on the website are skipped, so you can run it as often as you like.
3. **Check the result** with a preview (`make serve`, then open <http://localhost:5000/explore/videos/>), or read the new files.
   You can correct them by hand, just like any other page; the script never changes an existing page.
4. **Commit and push** the new files in `content/explore/videos/` and `static/img/videos/`.

## What the script takes from PeerTube

| From PeerTube | On the website |
| --- | --- |
| Title | `title:` and the file name, which becomes the web address |
| Original publication date, or else the date it was published on PeerTube | `date:` |
| Thumbnail | `image:`, shown on the card |
| Description | The text above the video; paragraphs, line breaks, bulleted lists, bold, italics and links are kept |
| Start of the description | `summary:`, shown on the card and used by search engines |
| The video | The embedded player, with a link to the video on PeerTube below it |
| Private, unlisted, internal and password-protected videos, live streams | Not included |
| Comments, tags, subtitles, number of views | Not copied (subtitles are available in the player) |

## Adding a video by hand

Without Python, you can create the file on GitHub, as for a news item (see [ADDING_NEWS.md](ADDING_NEWS.md)).
Create for example `content/explore/videos/my-video.html`:

```html
title: My video
layout: article
date: 2026-12-10
category: Videos
tags: Videos
image: /static/img/videos/my-video.jpg
intro: Optional bold line under the title
summary: One or two sentences for the card.
---
<p>In this video, ...</p>

<div class="video"><iframe src="https://video.edu.nl/videos/embed/hnYeWQHg1DkeZQmSRqm3hF" title="My video" allowfullscreen loading="lazy"></iframe></div>

<p><a href="https://video.edu.nl/w/hnYeWQHg1DkeZQmSRqm3hF">Watch this video on PeerTube</a></p>
```

The code after `/embed/` and `/w/` is the id of the video; you find it in the address behind *Share* on the PeerTube page.
Keep `tags: Videos`: without it the video does not appear on the videos page.
Add `featured: yes` to the header to also show the video in the *Spotlight* on the home page.

## When something goes wrong

- **A video is not found**: check on PeerTube that it is *Public*, has finished processing, and belongs to the `vhp4safety` account.
- **"already on the site, same title"**: a page tagged `Videos` has the same title, for example a news item with an older copy of the video on Vimeo. If it is a different video, give it another title on PeerTube.
- **"no description on PeerTube"**: the page only has the player. Add a text and a `summary:` by hand, or add the description on PeerTube, delete the new file and run the script again.
- **The title or description changed on PeerTube**: existing pages are not updated. Edit the page by hand, or delete its file and run the script again (this also removes your own changes to it).
- **Removing a video from the website**: delete its file from `content/explore/videos/` and its image from `static/img/videos/`. As long as the video is public on PeerTube, the script will add it again the next time; do not commit that file.
