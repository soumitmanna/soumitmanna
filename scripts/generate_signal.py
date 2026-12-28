from datetime import datetime, timezone, date, timedelta
from pathlib import Path
from html import escape
import xml.etree.ElementTree as ET

# ==========================================
# SM / LUMINOUS CONTRIBUTION SIGNAL
# Carbon x Pastel Sage
# Motion Edition
# ==========================================

OUTPUT = Path("assets/contribution-signal.svg")

SAGE = "#BDD0B9"
IVORY = "#F0F0ED"
CARBON = "#101113"

PALETTE = [
    "#1B241E",
    "#35483A",
    "#58765D",
    "#8FA28D",
    "#DCEBD6"
]


# ==========================================
# 01 / PROCESS CONTRIBUTION DATA
# ==========================================

def prepare_activity(days):

    activity = {}

    for entry in days:
        day = date.fromisoformat(entry["date"])
        activity[day] = int(entry["contributionCount"])

    if not activity:
        raise ValueError("No contribution calendar received.")

    ordered = sorted(activity.items())

    total = sum(activity.values())

    active_days = sum(
        count > 0 for count in activity.values()
    )

    peak = max(activity.values())

    # Align the matrix to Sunday-based weeks.

    first_day = ordered[0][0]

    start = first_day - timedelta(
        days=(first_day.weekday() + 1) % 7
    )

    last_day = ordered[-1][0]

    week_count = ((last_day - start).days // 7) + 1

    return {
        "activity": activity,
        "ordered": ordered,
        "total": total,
        "active_days": active_days,
        "peak": peak,
        "start": start,
        "last_day": last_day,
        "week_count": week_count
    }


# ==========================================
# 02 / DEVELOPMENT SIGNAL
# ==========================================

def build_wave(data):

    activity = data["activity"]
    start = data["start"]
    week_count = data["week_count"]

    weekly_totals = []

    for week in range(week_count):

        total = sum(
            activity.get(
                start + timedelta(days=week * 7 + day),
                0
            )
            for day in range(7)
        )

        weekly_totals.append(total)

    maximum = max(max(weekly_totals), 1)

    left = 85
    right = 935
    baseline = 450
    graph_height = 165

    points = []

    for index, count in enumerate(weekly_totals):

        x = left + (
            index / max(week_count - 1, 1)
        ) * (right - left)

        y = baseline - (
            count / maximum
        ) * graph_height

        points.append((x, y))

    wave = "M " + " L ".join(
        f"{x:.2f} {y:.2f}"
        for x, y in points
    )

    area = (
        wave
        + f" L {right} {baseline}"
        + f" L {left} {baseline} Z"
    )

    peaks = []

    for index, count in enumerate(weekly_totals):

        if count == 0:
            continue

        if count == max(weekly_totals):

            x, y = points[index]

            peaks.append(f"""
            <g class="pulse">
              <circle cx="{x:.2f}" cy="{y:.2f}"
                      r="11" fill="{SAGE}"
                      filter="url(#glow)" opacity=".6"/>
              <circle cx="{x:.2f}" cy="{y:.2f}"
                      r="4" fill="url(#pearl)"/>
            </g>
            """)

    month_labels = []
    last_month = None
    last_label_x = -100

    for index in range(week_count):

        current = start + timedelta(weeks=index)

        month = (current.year, current.month)

        if month != last_month:

            x = left + (
                index / max(week_count - 1, 1)
            ) * (right - left)

            if x - last_label_x >= 35:

                month_labels.append(f"""
                <text x="{x:.2f}" y="482"
                      class="body" font-size="11">
                  {current.strftime("%b").upper()}
                </text>
                """)

                last_label_x = x
                last_month = month


    grid = []

    for index in range(5):

        y = baseline - index * graph_height / 4

        value = maximum * index / 4

        grid.append(f"""
        <path d="M85 {y:.2f} H935"
              stroke="{SAGE}"
              stroke-opacity=".12"
              stroke-dasharray="3 6"/>
        <text x="74" y="{y + 4:.2f}"
              text-anchor="end"
              class="body" font-size="10">
          {value:g}
        </text>
        """)

    return {
        "wave": wave,
        "area": area,
        "peaks": "".join(peaks),
        "labels": "".join(month_labels),
        "grid": "".join(grid)
    }


# ==========================================
# 03 / REACTIVE ACTIVITY MATRIX
# ==========================================

def activity_level(count, peak):

    if count <= 0:
        return 0

    if peak <= 1:
        return 4

    return min(
        4,
        max(1, (count * 4 + peak - 1) // peak)
    )


def build_matrix(data):

    activity = data["activity"]
    start = data["start"]
    week_count = data["week_count"]
    peak = data["peak"]

    cells = []
    labels = []

    left = 65
    top = 660
    width = 870

    pitch = width / week_count
    cell_size = pitch - 2.5

    last_month = None
    last_label_x = -100

    for week in range(week_count):

        week_date = start + timedelta(weeks=week)

        x = left + week * pitch

        month = (week_date.year, week_date.month)

        if month != last_month:

            if x - last_label_x >= 35:

                labels.append(f"""
                <text x="{x:.2f}" y="646"
                      class="body" font-size="11">
                  {week_date.strftime("%b").upper()}
                </text>
                """)

                last_label_x = x
                last_month = month

        # Stagger the animation from left to right.

        delay = -9 + (
            week * 7.1 / max(week_count - 1, 1)
        )

        for weekday in range(7):

            current = start + timedelta(
                days=week * 7 + weekday
            )

            if current not in activity:
                continue

            count = activity[current]

            level = activity_level(count, peak)

            y = top + weekday * pitch

            cells.append(f"""
            <rect x="{x:.3f}" y="{y:.3f}"
                  width="{cell_size:.3f}"
                  height="{cell_size:.3f}"
                  rx="2"
                  fill="{PALETTE[level]}"
                  stroke="#829782"
                  stroke-opacity=".18"
                  stroke-width=".7">
              <title>{current.isoformat()}:
                {count} contributions</title>
            </rect>
            """)

            # Only genuine active days illuminate.
            # Inactive days remain unchanged.

            if level > 0:

                cells.append(f"""
                <g class="matrix-signal"
                   style="animation-delay:{delay:.3f}s">

                  <rect x="{x - 1:.3f}"
                        y="{y - 1:.3f}"
                        width="{cell_size + 2:.3f}"
                        height="{cell_size + 2:.3f}"
                        rx="3"
                        fill="{SAGE}"
                        opacity="{level * .18:.2f}"
                        filter="url(#matrixGlow)"/>

                  <rect x="{x:.3f}"
                        y="{y:.3f}"
                        width="{cell_size:.3f}"
                        height="{cell_size:.3f}"
                        rx="2"
                        fill="#E5F0DF"
                        opacity="{level * .19:.2f}"/>

                </g>
                """)

    return "".join(cells), "".join(labels)


# ==========================================
# 04 / GENERATE LUMINOUS SIGNAL SVG
# ==========================================

def generate_signal(days):

    data = prepare_activity(days)

    graph = build_wave(data)

    matrix, matrix_labels = build_matrix(data)

    updated = datetime.now(timezone.utc).strftime(
        "%d %b %Y"
    ).upper()

    metrics = [
        (
            "CONTRIBUTIONS",
            data["total"],
            "Past-year activity"
        ),
        (
            "ACTIVE DAYS",
            data["active_days"],
            "Days with contributions"
        ),
        (
            "PEAK ACTIVITY",
            data["peak"],
            "Contributions in one day"
        )
    ]

    metric_svg = []

    for index, (label, value, subtitle) in enumerate(metrics):

        x = 36 + index * 314

        metric_svg.append(f"""
        <g transform="translate({x} 900)">

          <rect width="300" height="130" rx="16"
                fill="url(#panel)"
                stroke="#526354"/>

          <text x="20" y="29"
                class="meta" font-size="12">
            {label}
          </text>

          <text x="20" y="78"
                class="heading" font-size="39">
            {value:,}
          </text>

          <text x="20" y="106"
                class="body" font-size="14">
            {subtitle}
          </text>

          <path d="M110 129 H275"
                stroke="url(#light)"
                class="pulse"/>

        </g>
        """)

    return f"""<svg xmlns="http://www.w3.org/2000/svg"
      width="1000" height="1170"
      viewBox="0 0 1000 1170"
      role="img" aria-labelledby="title desc">

<title id="title">SM — Luminous Contribution Signal</title>

<desc id="desc">
  GitHub contribution activity with an animated
  development signal, reactive contribution matrix
  and annual activity metrics.
</desc>

<style>

.heading {{
  font-family: Arial, Helvetica, sans-serif;
  font-weight: 700;
  fill: {IVORY};
}}

.meta {{
  font-family: Consolas, 'Courier New', monospace;
  letter-spacing: 1.5px;
  fill: {SAGE};
}}

.body {{
  font-family: Arial, Helvetica, sans-serif;
  fill: #B3BAB2;
}}

.pulse {{
  animation: breathe 5s ease-in-out infinite;
}}

.matrix-signal {{
  opacity: 0;
  animation: matrixWave 9s linear infinite;
}}

@keyframes breathe {{
  0%, 100% {{ opacity: 1; }}
  50% {{ opacity: .45; }}
}}

@keyframes matrixWave {{
  0%, 100% {{ opacity: 0; }}
  4% {{ opacity: .3; }}
  9% {{ opacity: 1; }}
  14% {{ opacity: .45; }}
  22%, 99% {{ opacity: 0; }}
}}

@media (prefers-reduced-motion: reduce) {{
  .pulse, .matrix-signal {{
    animation: none !important;
  }}
  .matrix-signal {{
    opacity: 0;
  }}
  .traveller {{
    display: none;
  }}
}}

</style>

<defs>

  <!-- Signature carbon workspace -->

  <linearGradient id="surface"
    x1="0%" y1="0%" x2="100%" y2="100%">
    <stop stop-color="#101113"/>
    <stop offset=".6" stop-color="#131715"/>
    <stop offset="1" stop-color="#202D23"/>
  </linearGradient>

  <linearGradient id="panel"
    x1="0%" y1="0%" x2="100%" y2="100%">
    <stop stop-color="#151817"/>
    <stop offset=".6" stop-color="#19231C"/>
    <stop offset="1" stop-color="#293B2E"/>
  </linearGradient>

  <!-- Luminous area beneath the contribution wave -->

  <linearGradient id="area"
    x1="0%" y1="0%" x2="0%" y2="100%">
    <stop stop-color="{SAGE}" stop-opacity=".28"/>
    <stop offset="1" stop-color="{SAGE}"
          stop-opacity="0"/>
  </linearGradient>

  <radialGradient id="halo">
    <stop stop-color="{SAGE}" stop-opacity=".25"/>
    <stop offset=".5" stop-color="{SAGE}"
          stop-opacity=".07"/>
    <stop offset="1" stop-color="{SAGE}"
          stop-opacity="0"/>
  </radialGradient>

  <radialGradient id="pearl"
    cx="30%" cy="25%" r="80%">
    <stop stop-color="{IVORY}"/>
    <stop offset=".5" stop-color="{SAGE}"/>
    <stop offset="1" stop-color="#718773"/>
  </radialGradient>

  <linearGradient id="light">
    <stop stop-color="{SAGE}" stop-opacity="0"/>
    <stop offset=".5" stop-color="#E5F0DF"/>
    <stop offset="1" stop-color="{SAGE}"
          stop-opacity="0"/>
  </linearGradient>

  <filter id="glow"
    x="-150%" y="-150%"
    width="400%" height="400%">
    <feGaussianBlur stdDeviation="5"/>
  </filter>

  <filter id="matrixGlow"
    x="-150%" y="-150%"
    width="400%" height="400%">
    <feGaussianBlur stdDeviation="3.5"/>
  </filter>

  <clipPath id="frame">
    <rect x="18" y="18"
          width="964" height="1134" rx="22"/>
  </clipPath>

  <path id="signalPath"
        d="{graph['wave']}"/>

</defs>

<!-- ================================= -->
<!-- MAIN WORKSPACE                    -->
<!-- ================================= -->

<rect width="1000" height="1170"
      rx="26" fill="{CARBON}"/>

<rect x="18" y="18"
      width="964" height="1134"
      rx="22"
      fill="url(#surface)"
      stroke="#738574"
      stroke-width="1.4"/>

<g clip-path="url(#frame)">

<ellipse cx="950" cy="1020"
         rx="470" ry="480"
         fill="url(#halo)"/>

<!-- Workspace header -->

<text x="45" y="61"
      class="meta" font-size="15">
  SM / CONTRIBUTION SIGNAL
</text>

<g class="pulse">
  <circle cx="735" cy="55" r="10"
          fill="{SAGE}" filter="url(#glow)"/>
  <circle cx="735" cy="55" r="4"
          fill="{IVORY}"/>
</g>

<text x="950" y="61"
      text-anchor="end"
      class="meta" font-size="12">
  AUTOMATED SNAPSHOT
</text>

<path d="M18 86 H982" stroke="#353638"/>

<!-- Introduction -->

<text x="45" y="145"
      class="heading" font-size="43">
  Every contribution leaves a signal.
</text>

<text x="45" y="182"
      class="body" font-size="19">
  A visual rhythm of building, learning and continuous evolution.
</text>

<!-- ================================= -->
<!-- 01 / DEVELOPMENT SIGNAL           -->
<!-- ================================= -->

<rect x="36" y="215"
      width="928" height="340"
      rx="17"
      fill="url(#panel)"
      stroke="#526354"/>

<text x="65" y="247"
      class="meta" font-size="12">
  01 / DEVELOPMENT SIGNAL
</text>

<text x="935" y="247"
      class="meta" font-size="11"
      text-anchor="end">
  WEEKLY CONTRIBUTIONS
</text>

{graph['grid']}

<path d="{graph['area']}"
      fill="url(#area)"/>

<!-- Diffused signal glow -->

<use href="#signalPath"
     fill="none"
     stroke="{SAGE}"
     stroke-width="8"
     stroke-linejoin="round"
     opacity=".38"
     filter="url(#glow)"/>

<!-- Main contribution signal -->

<use href="#signalPath"
     fill="none"
     stroke="#9DB39A"
     stroke-width="1.8"
     stroke-linejoin="round"
     stroke-linecap="round"/>

{graph['peaks']}

<!-- Travelling luminous pearl -->

<g class="traveller">

  <circle r="11"
          fill="{SAGE}"
          filter="url(#glow)"
          opacity=".85"/>

  <circle r="5"
          fill="url(#pearl)"/>

  <circle r="2.5"
          fill="{IVORY}"/>

  <animateMotion dur="13s"
                 repeatCount="indefinite">
    <mpath href="#signalPath"/>
  </animateMotion>

</g>

{graph['labels']}

<text x="500" y="527"
      text-anchor="middle"
      class="meta" font-size="11">
  CONTRIBUTION ACTIVITY / PAST YEAR
</text>

<!-- ================================= -->
<!-- 02 / REACTIVE ACTIVITY MATRIX     -->
<!-- ================================= -->

<rect x="36" y="575"
      width="928" height="305"
      rx="17"
      fill="url(#panel)"
      stroke="#526354"/>

<text x="65" y="610"
      class="meta" font-size="12">
  02 / ACTIVITY MATRIX
</text>

<text x="935" y="610"
      class="meta" font-size="11"
      text-anchor="end">
  {data['week_count']} WEEKS
</text>

{matrix_labels}

{matrix}

<!-- Activity intensity legend -->

<text x="415" y="837"
      class="body" font-size="11"
      text-anchor="end">
  LESS ACTIVE
</text>

<rect x="432" y="826" width="15" height="15"
      rx="3" fill="{PALETTE[0]}"/>

<rect x="454" y="826" width="15" height="15"
      rx="3" fill="{PALETTE[1]}"/>

<rect x="476" y="826" width="15" height="15"
      rx="3" fill="{PALETTE[2]}"/>

<rect x="498" y="826" width="15" height="15"
      rx="3" fill="{PALETTE[3]}"/>

<rect x="520" y="826" width="15" height="15"
      rx="3" fill="{SAGE}"
      filter="url(#matrixGlow)"
      opacity=".7"/>

<rect x="520" y="826" width="15" height="15"
      rx="3" fill="{PALETTE[4]}"/>

<text x="550" y="837"
      class="body" font-size="11">
  MORE ACTIVE
</text>

<!-- ================================= -->
<!-- 03 / ACTIVITY SUMMARY             -->
<!-- ================================= -->

{''.join(metric_svg)}

<!-- Signature closing statement -->

<g class="pulse">

  <circle cx="245" cy="1074"
          r="10"
          fill="{SAGE}"
          filter="url(#glow)"/>

  <circle cx="245" cy="1074"
          r="4" fill="{IVORY}"/>

</g>

<text x="515" y="1079"
      text-anchor="middle"
      class="meta" font-size="14">
  SMALL SIGNALS. CONTINUOUS EVOLUTION.
</text>

<path d="M18 1104 H982"
      stroke="#353638"/>

<text x="45" y="1131"
      class="meta" font-size="11">
  GITHUB DATA / UPDATED {updated}
</text>

<text x="950" y="1131"
      text-anchor="end"
      class="meta" font-size="11">
  SM / SIGNAL
</text>

</g>

</svg>"""


# ==========================================
# 05 / SAVE THE GENERATED ASSET
# ==========================================

def save_signal(days):

    svg = generate_signal(days)

    # Validate XML before replacing the asset.

    ET.fromstring(svg)

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary = OUTPUT.with_suffix(".tmp")

    temporary.write_text(
        svg,
        encoding="utf-8"
    )

    temporary.replace(OUTPUT)

    print("SM / Luminous Contribution Signal generated.")

    print(f"Saved to: {OUTPUT}")
