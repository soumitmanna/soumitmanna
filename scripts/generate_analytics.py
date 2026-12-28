import os
import json
from urllib.request import Request, urlopen
from datetime import datetime, timezone, date, timedelta
from collections import defaultdict
from pathlib import Path
from html import escape
from generate_signal import save_signal
# ==========================================
# SM / LUMINOUS ANALYTICS CONSOLE
# Carbon x Pastel Sage
# ==========================================

USERNAME = "soumitmanna"
TOKEN = os.environ.get("GITHUB_TOKEN")

OUTPUT = Path("assets/github-analytics.svg")

SAGE = "#BDD0B9"
IVORY = "#F0F0ED"
CARBON = "#101113"
SILVER = "#A3A3A3"

if not TOKEN:
    raise RuntimeError("GITHUB_TOKEN is not configured.")


# ==========================================
# 01 / GITHUB DATA CONNECTION
# ==========================================

def github_request(url, payload=None):

    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "SM-Luminous-Analytics"
    }

    data = (
        json.dumps(payload).encode("utf-8")
        if payload is not None else None
    )

    request = Request(url, data=data, headers=headers)

    with urlopen(request, timeout=40) as response:
        return json.loads(response.read().decode("utf-8"))


def graphql(query, variables):

    result = github_request(
        "https://api.github.com/graphql",
        {
            "query": query,
            "variables": variables
        }
    )

    if result.get("errors"):
        raise RuntimeError(str(result["errors"]))

    return result["data"]


# ==========================================
# 02 / ACCOUNT STATISTICS
# ==========================================

def fetch_account():

    query = """
    query($login: String!) {
      user(login: $login) {
        followers {
          totalCount
        }
        contributionsCollection {
          totalPullRequestContributions
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """

    user = graphql(
        query,
        {"login": USERNAME}
    )["user"]

    collection = user["contributionsCollection"]
    calendar = collection["contributionCalendar"]

    days = []

    for week in calendar["weeks"]:
        days.extend(week["contributionDays"])

    return {
        "followers": user["followers"]["totalCount"],
        "pull_requests": collection[
            "totalPullRequestContributions"
        ],
        "contributions": calendar["totalContributions"],
        "days": days
    }


# ==========================================
# 03 / PUBLIC REPOSITORIES
# ==========================================

def fetch_repositories():

    repositories = []
    page = 1

    while True:

        batch = github_request(
            f"https://api.github.com/users/{USERNAME}"
            f"/repos?type=owner&per_page=100&page={page}"
        )

        repositories.extend(
            repo for repo in batch
            if not repo["private"]
        )

        if len(batch) < 100:
            break

        page += 1

    return repositories


def fetch_languages(repositories):

    totals = defaultdict(int)

    for repo in repositories:

        # Exclude forks and the profile README repository.

        if repo["fork"]:
            continue

        if repo["name"].lower() == USERNAME.lower():
            continue

        languages = github_request(repo["languages_url"])

        for language, byte_count in languages.items():
            totals[language] += byte_count

    total_bytes = sum(totals.values())

    if total_bytes == 0:
        return []

    ordered = sorted(
        totals.items(),
        key=lambda item: item[1],
        reverse=True
    )

    results = [
        (name, count / total_bytes * 100)
        for name, count in ordered[:4]
    ]

    other = sum(count for _, count in ordered[4:])

    if other:
        results.append(
            ("Other", other / total_bytes * 100)
        )

    return results


# ==========================================
# 04 / CONTRIBUTION STREAKS
# ==========================================

def calculate_streaks(days):

    activity = {
        date.fromisoformat(day["date"]):
        day["contributionCount"]
        for day in days
    }

    longest = 0
    running = 0
    previous = None

    for day in sorted(activity):

        if activity[day] > 0:

            if previous == day - timedelta(days=1):
                running += 1
            else:
                running = 1

            longest = max(longest, running)

        else:
            running = 0

        previous = day

    today = datetime.now(timezone.utc).date()
    cursor = today

    # An unfinished current day does not break a streak.

    if activity.get(cursor, 0) == 0:
        cursor -= timedelta(days=1)

    current = 0

    while activity.get(cursor, 0) > 0:
        current += 1
        cursor -= timedelta(days=1)

    return current, longest


# ==========================================
# 05 / SVG GENERATION
# ==========================================

def generate_svg(stats, languages):

    palette = [
        "#BDD0B9",
        "#819981",
        "#526B58",
        "#A3A3A3",
        "#414B43"
    ]

    metric_items = [
        (
            "REPOSITORIES",
            stats["repositories"],
            "Public projects"
        ),
        (
            "STARS EARNED",
            stats["stars"],
            "Public repositories"
        ),
        (
            "PULL REQUESTS",
            stats["pull_requests"],
            "Past-year contributions"
        ),
        (
            "FOLLOWERS",
            stats["followers"],
            "Developer network"
        )
    ]

    metric_svg = []

    for index, (label, value, sub) in enumerate(metric_items):

        x = 510 + (index % 2) * 222
        y = 225 + (index // 2) * 145

        metric_svg.append(f"""
        <g transform="translate({x} {y})">

          <rect width="207" height="130" rx="16"
                fill="url(#panel)"
                stroke="#526354"/>

          <text x="17" y="28"
                class="meta" font-size="12">
            {label}
          </text>

          <text x="17" y="78"
                class="heading" font-size="37">
            {value:,}
          </text>

          <text x="17" y="107"
                class="body" font-size="13">
            {sub}
          </text>

          <path d="M80 129 H187"
                stroke="url(#light)"
                class="pulse"/>

        </g>
        """)

    # Language distribution bar and legend.

    bar_svg = []
    legend_svg = []

    cursor = 65

    for index, (name, percentage) in enumerate(languages):

        color = palette[index % len(palette)]
        segment_width = 870 * percentage / 100

        bar_svg.append(f"""
        <rect x="{cursor:.3f}" y="906"
              width="{segment_width:.3f}" height="20"
              fill="{color}"/>
        """)

        cursor += segment_width

        column = index % 2
        row = index // 2

        x = 65 + column * 445
        y = 966 + row * 35

        legend_svg.append(f"""
        <circle cx="{x + 5}" cy="{y - 5}"
                r="5" fill="{color}"/>

        <text x="{x + 23}" y="{y}"
              class="body" font-size="17">
          {escape(name)}
        </text>

        <text x="{x + 402}" y="{y}"
              class="meta" font-size="15"
              text-anchor="end">
          {percentage:.1f}%
        </text>
        """)

    if not languages:

        legend_svg.append("""
        <text x="65" y="970"
              class="body" font-size="17">
          No public repository language data available.
        </text>
        """)

    updated = datetime.now(timezone.utc).strftime(
        "%d %b %Y"
    ).upper()

    return f"""<svg xmlns="http://www.w3.org/2000/svg"
      width="1000" height="1210"
      viewBox="0 0 1000 1210"
      role="img" aria-labelledby="title desc">

<title id="title">SM — Luminous GitHub Analytics</title>

<desc id="desc">
  Automatically generated GitHub activity statistics
  for {USERNAME}, with animated orbital analytics,
  development streaks and repository languages.
</desc>

<style>

.heading {{
  font-family: Arial, Helvetica, sans-serif;
  font-weight: 700;
  fill: {IVORY};
}}

.meta {{
  font-family: Consolas, 'Courier New', monospace;
  letter-spacing: 1.4px;
  fill: {SAGE};
}}

.body {{
  font-family: Arial, Helvetica, sans-serif;
  fill: #B3BAB2;
}}

.orbit {{
  transform-origin: 0px 0px;
  animation: spin 24s linear infinite;
}}

.reverse {{
  transform-origin: 0px 0px;
  animation: spin 35s linear infinite reverse;
}}

.pulse {{
  animation: breathe 5s ease-in-out infinite;
}}

.travel {{
  animation: travel 7s linear infinite;
}}

.sweep {{
  animation: sweep 9s linear infinite;
}}

@keyframes spin {{
  to {{ transform: rotate(360deg); }}
}}

@keyframes breathe {{
  0%,100% {{ opacity: 1; }}
  50% {{ opacity: .45; }}
}}

@keyframes travel {{
  from {{ transform: translateX(0); }}
  to {{ transform: translateX(1070px); }}
}}

@keyframes sweep {{
  from {{ transform: translateX(0); }}
  to {{ transform: translateX(1070px); }}
}}

@media (prefers-reduced-motion: reduce) {{
  .orbit, .reverse, .pulse, .travel, .sweep {{
    animation: none !important;
  }}
}}

</style>

<defs>

  <linearGradient id="surface"
    x1="0%" y1="0%" x2="100%" y2="100%">
    <stop stop-color="#101113"/>
    <stop offset=".55" stop-color="#131715"/>
    <stop offset="1" stop-color="#202D23"/>
  </linearGradient>

  <linearGradient id="panel"
    x1="0%" y1="0%" x2="100%" y2="100%">
    <stop stop-color="#151817"/>
    <stop offset=".6" stop-color="#19231C"/>
    <stop offset="1" stop-color="#293B2E"/>
  </linearGradient>

  <radialGradient id="glass"
    cx="25%" cy="18%" r="95%">
    <stop stop-color="#DCEBD6"/>
    <stop offset=".22" stop-color="#829782"/>
    <stop offset=".48" stop-color="#405744"/>
    <stop offset=".75" stop-color="#19271E"/>
    <stop offset=".91" stop-color="#405744"/>
    <stop offset="1" stop-color="#BDD0B9"/>
  </radialGradient>

  <radialGradient id="halo">
    <stop stop-color="#BDD0B9" stop-opacity=".28"/>
    <stop offset=".5" stop-color="#BDD0B9"
          stop-opacity=".08"/>
    <stop offset="1" stop-color="#BDD0B9"
          stop-opacity="0"/>
  </radialGradient>

  <linearGradient id="light">
    <stop stop-color="#BDD0B9" stop-opacity="0"/>
    <stop offset=".5" stop-color="#E5F0DF"/>
    <stop offset="1" stop-color="#BDD0B9"
          stop-opacity="0"/>
  </linearGradient>

  <linearGradient id="shine">
    <stop stop-color="#F0F0ED" stop-opacity="0"/>
    <stop offset=".5" stop-color="#F0F0ED"
          stop-opacity=".35"/>
    <stop offset="1" stop-color="#F0F0ED"
          stop-opacity="0"/>
  </linearGradient>

  <filter id="glow"
    x="-150%" y="-150%"
    width="400%" height="400%">
    <feGaussianBlur stdDeviation="5"/>
  </filter>

  <filter id="soft"
    x="-100%" y="-100%"
    width="300%" height="300%">
    <feGaussianBlur stdDeviation="13"/>
  </filter>

  <clipPath id="rhythmClip">
    <rect x="65" y="741" width="870" height="8"/>
  </clipPath>

  <clipPath id="languageClip">
    <rect x="65" y="906"
          width="870" height="20" rx="10"/>
  </clipPath>

  <clipPath id="frame">
    <rect x="18" y="18" width="964"
          height="1174" rx="22"/>
  </clipPath>

</defs>

<!-- Main workspace -->

<rect width="1000" height="1210"
      rx="26" fill="{CARBON}"/>

<rect x="18" y="18"
      width="964" height="1174" rx="22"
      fill="url(#surface)"
      stroke="#738574" stroke-width="1.4"/>

<g clip-path="url(#frame)">

<ellipse cx="950" cy="1060"
         rx="500" ry="460"
         fill="url(#halo)"/>

<!-- Header -->

<text x="45" y="61" class="meta" font-size="15">
  SM / GITHUB ANALYTICS
</text>

<g class="pulse">
  <circle cx="735" cy="55" r="9"
          fill="{SAGE}" filter="url(#glow)"/>
  <circle cx="735" cy="55" r="4" fill="{IVORY}"/>
</g>

<text x="950" y="61" text-anchor="end"
      class="meta" font-size="12">
  AUTOMATED SNAPSHOT
</text>

<path d="M18 86 H982" stroke="#353638"/>

<text x="45" y="145"
      class="heading" font-size="43">
  Progress, quantified.
</text>

<text x="45" y="182"
      class="body" font-size="19">
  A living record of exploration, development and consistency.
</text>

<!-- 01 / Activity Core -->

<g transform="translate(275 365)">

  <circle r="205" fill="url(#halo)"/>

  <circle r="165" fill="none"
          stroke="{SAGE}" stroke-opacity=".13"/>

  <g class="orbit" fill="none" stroke="{SAGE}">

    <circle r="150"
            stroke-dasharray="2 8"
            opacity=".4"/>

    <circle r="150"
            stroke-dasharray="95 847.5"
            stroke-width="2.5"
            stroke-linecap="round"/>

    <circle cx="150" r="10"
            fill="{SAGE}"
            filter="url(#glow)"/>

    <circle cx="150" r="4"
            fill="{IVORY}"/>

  </g>

  <g class="reverse" fill="none" stroke="{SAGE}">

    <circle r="129" opacity=".25"/>

    <circle r="129"
            stroke-dasharray="55 755.5"
            stroke-width="1.8"
            stroke-linecap="round"/>

  </g>

  <circle r="108"
          fill="{SAGE}"
          opacity=".22"
          filter="url(#soft)"/>

  <circle r="105"
          fill="url(#glass)"
          stroke="{SAGE}" stroke-width="1.5"/>

  <circle r="97"
          fill="#142018"
          opacity=".33"/>

  <text y="8" text-anchor="middle"
        class="heading" font-size="52">
    {stats["contributions"]:,}
  </text>

  <text y="35" text-anchor="middle"
        class="meta" font-size="11">
    CONTRIBUTIONS
  </text>

  <text y="54" text-anchor="middle"
        class="meta" font-size="9">
    PAST YEAR
  </text>

</g>

<text x="275" y="558" text-anchor="middle"
      class="meta" font-size="13">
  01 / ACTIVITY CORE
</text>

{''.join(metric_svg)}

<!-- 02 / Development Rhythm -->

<rect x="36" y="595"
      width="928" height="178" rx="17"
      fill="url(#panel)"
      stroke="#526354"/>

<text x="65" y="625"
      class="meta" font-size="12">
  02 / DEVELOPMENT RHYTHM
</text>

<text x="65" y="660"
      class="heading" font-size="27">
  Consistency over time.
</text>

<text x="115" y="690"
      class="body" font-size="16">
  Current streak
</text>

<text x="115" y="725"
      class="heading" font-size="29">
  {stats["current_streak"]} days
</text>

<path d="M500 681 V730"
      stroke="#526354"/>

<text x="565" y="690"
      class="body" font-size="16">
  Longest streak (past year)
</text>

<text x="565" y="725"
      class="heading" font-size="29">
  {stats["longest_streak"]} days
</text>

<path d="M65 745 H935"
      stroke="#526354"
      stroke-opacity=".65"/>

<g clip-path="url(#rhythmClip)">

  <g class="travel">
    <rect x="-140" y="742"
          width="140" height="6" rx="3"
          fill="url(#light)"
          filter="url(#glow)"/>

    <rect x="-140" y="744"
          width="140" height="2" rx="1"
          fill="url(#light)"/>
  </g>

</g>

<!-- 03 / Language Distribution -->

<rect x="36" y="795"
      width="928" height="290" rx="17"
      fill="url(#panel)"
      stroke="#526354"/>

<text x="65" y="828"
      class="meta" font-size="12">
  03 / LANGUAGE DISTRIBUTION
</text>

<text x="65" y="865"
      class="heading" font-size="28">
  Languages in practice.
</text>

<text x="65" y="886"
      class="body" font-size="13">
  Public, non-fork project repositories by language bytes.
</text>

<rect x="65" y="906" width="870" height="20"
      rx="10" fill="#293B2E"/>

<g clip-path="url(#languageClip)">

  {''.join(bar_svg)}

  <rect class="sweep"
        x="-130" y="906"
        width="130" height="20"
        fill="url(#shine)"/>

</g>

{''.join(legend_svg)}

<!-- Closing philosophy -->

<text x="500" y="1126"
      text-anchor="middle"
      class="meta" font-size="14">
  MEASURE PROGRESS. KEEP EVOLVING.
</text>

<path d="M18 1151 H982"
      stroke="#353638"/>

<text x="45" y="1177"
      class="meta" font-size="11">
  GITHUB DATA / UPDATED {updated}
</text>

<text x="950" y="1177"
      text-anchor="end"
      class="meta" font-size="11">
  SM / ANALYTICS
</text>

</g>
</svg>"""


# ==========================================
# 06 / GENERATE DASHBOARD
# ==========================================

def main():

    print("SM / Fetching GitHub analytics...")

    stats = fetch_account()
    repositories = fetch_repositories()

    stats["repositories"] = len(repositories)

    stats["stars"] = sum(
        repo["stargazers_count"]
        for repo in repositories
    )

    current, longest = calculate_streaks(stats["days"])

    stats["current_streak"] = current
    stats["longest_streak"] = longest

    languages = fetch_languages(repositories)

    svg = generate_svg(stats, languages)

    # Validate XML before replacing the existing asset.

    import xml.etree.ElementTree as ET
    ET.fromstring(svg)

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary = OUTPUT.with_suffix(".tmp")
    temporary.write_text(svg, encoding="utf-8")
    temporary.replace(OUTPUT)

    save_signal(stats["days"])

    print("SM / Luminous Analytics Console generated.")
    print(f"Saved to: {OUTPUT}")


if __name__ == "__main__":
    main()
