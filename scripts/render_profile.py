#!/usr/bin/env python3
"""Gera o cartão SVG animado (neon/cyberpunk) de contribuições do mês atual."""
import calendar as pycal
import datetime as dt
import json
import math
import os
import urllib.request
from pathlib import Path

LOGIN = "jonaskenpachi3-design"
OUTPUT = Path("assets/contributions.svg")
WEEKDAYS = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"]

QUERY = """
query($login:String!, $from:DateTime!, $to:DateTime!) {
  user(login:$login) {
    contributionsCollection(from:$from, to:$to) {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
  }
}
"""

CSS = """
.m{font-family:'JetBrains Mono','Fira Code',Consolas,Menlo,'DejaVu Sans Mono',monospace}
.fb{transform-box:fill-box}
@keyframes up{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes rise{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes beat{0%,100%{opacity:.55}50%{opacity:1}}
@keyframes scan{from{transform:translateX(0)}to{transform:translateX(840px)}}
@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:.2}}
.up{animation:up .8s cubic-bezier(.2,.7,.2,1) both}
.fade{animation:fade 1s ease both}
.bar{transform-origin:50% 100%;animation:rise .8s cubic-bezier(.2,.7,.2,1) both}
.today{animation:beat 1.6s ease-in-out infinite}
.scan{animation:scan 6s linear 2s infinite}
.dot{animation:blink 1.2s step-end infinite}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def fetch_calendar(token, today):
    month_start = today.replace(day=1)
    body = json.dumps({"query": QUERY, "variables": {
        "login": LOGIN,
        "from": month_start.isoformat() + "T00:00:00Z",
        "to": today.isoformat() + "T23:59:59Z",
    }}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "User-Agent": "github-profile-readme",
    })
    with urllib.request.urlopen(req, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise SystemExit(json.dumps(payload["errors"], ensure_ascii=False))
    user = payload.get("data", {}).get("user")
    if not user:
        raise SystemExit("Usuário não encontrado ou token sem permissão de leitura.")
    return user["contributionsCollection"]["contributionCalendar"]


def build_svg(calendar, today):
    month_start = today.replace(day=1)
    days_in_month = pycal.monthrange(today.year, today.month)[1]
    days = [d for week in calendar["weeks"] for d in week["contributionDays"]]
    days = [d for d in days if month_start.isoformat() <= d["date"] <= today.isoformat()]
    active_days = sum(int(d["contributionCount"]) > 0 for d in days)
    weekday_totals = [0] * 7
    by_date = {}
    for day in days:
        count = int(day["contributionCount"])
        weekday_totals[int(day["weekday"])] += count
        by_date[day["date"]] = count
    best_day = WEEKDAYS[max(range(7), key=lambda i: weekday_totals[i])] if any(weekday_totals) else "—"

    # Sequência corrente: se hoje ainda não houve atividade, considera o dia anterior.
    cursor = today if by_date.get(today.isoformat(), 0) else today - dt.timedelta(days=1)
    streak = 0
    while cursor >= month_start and by_date.get(cursor.isoformat(), 0) > 0:
        streak += 1
        cursor -= dt.timedelta(days=1)

    # Gráfico de barras (equalizador): uma barra por dia do mês, altura em escala de raiz quadrada.
    peak = max(by_date.values(), default=0)
    base_y, max_h, bar_w, step, x0 = 236, 118, 18, 26, 392
    bars, labels = [], []
    for index in range(days_in_month):
        date = month_start + dt.timedelta(days=index)
        x = x0 + index * step
        day_no = index + 1
        if day_no == 1 or day_no % 5 == 0 or day_no == days_in_month:
            labels.append(f'<text x="{x + bar_w / 2}" y="256" text-anchor="middle" fill="#8d7fb5" font-size="10">{day_no:02d}</text>')
        if date > today:
            bars.append(
                f'<rect x="{x}" y="{base_y - 4}" width="{bar_w}" height="4" rx="2" fill="none" '
                f'stroke="#33276b" stroke-dasharray="2 2"><title>{date.isoformat()}</title></rect>'
            )
            continue
        count = by_date.get(date.isoformat(), 0)
        delay = 0.4 + index * 0.04
        if count == 0:
            bars.append(
                f'<rect class="bar fb" style="animation-delay:{delay:.2f}s" x="{x}" y="{base_y - 4}" '
                f'width="{bar_w}" height="4" rx="2" fill="#2a2250"><title>{date.isoformat()}: 0 contribuições</title></rect>'
            )
            continue
        h = 14 + (max_h - 14) * math.sqrt(count / peak)
        cls = "bar fb" + (" today" if date == today else "")
        bars.append(
            f'<rect class="{cls}" style="animation-delay:{delay:.2f}s" x="{x}" y="{base_y - h:.1f}" '
            f'width="{bar_w}" height="{h:.1f}" rx="4" fill="url(#bar)">'
            f'<title>{date.isoformat()}: {count} contribuições</title></rect>'
        )
    chart = "".join(bars)
    ticks = "".join(labels)
    month_label = today.strftime("%m / %Y")
    total = calendar["totalContributions"]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="290" viewBox="0 0 1200 290" role="img" aria-labelledby="t d">
<title id="t">Atividade no GitHub — {month_label}</title>
<desc id="d">{total} contribuições no mês, {active_days} dias ativos e sequência corrente de {streak} dias.</desc>
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#0a0616"/><stop offset="1" stop-color="#12082a"/></linearGradient>
<linearGradient id="neon" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#00f0ff"/><stop offset=".55" stop-color="#8b5cff"/><stop offset="1" stop-color="#ff2bd6"/></linearGradient>
<linearGradient id="bar" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#ff2bd6"/><stop offset="1" stop-color="#00f0ff"/></linearGradient>
<linearGradient id="beam" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#00f0ff" stop-opacity="0"/><stop offset=".5" stop-color="#00f0ff" stop-opacity=".14"/><stop offset="1" stop-color="#00f0ff" stop-opacity="0"/></linearGradient>
<clipPath id="chartClip"><rect x="380" y="70" width="790" height="196"/></clipPath>
</defs>
<style>{CSS}</style>
<rect x="3" y="3" width="1194" height="284" rx="18" fill="url(#bg)"/>
<rect x="3" y="3" width="1194" height="2" rx="1" fill="url(#neon)"/>
<rect x="3" y="3" width="1194" height="284" rx="18" fill="none" stroke="#2a1a55" stroke-width="1.5"/>
<g class="m">
<g class="fade"><circle class="dot" cx="40" cy="42" r="5" fill="#ff2bd6"/>
<text x="56" y="47" fill="#f4eaff" font-size="17" font-weight="700" letter-spacing="1.5">ATIVIDADE_NO_GITHUB</text>
<text x="1166" y="46" text-anchor="end" fill="#8d7fb5" font-size="12" letter-spacing="1.5">{month_label}</text></g>
<rect x="34" y="62" width="1132" height="1" fill="#2a1a55"/>
<g class="up" style="animation-delay:.3s"><text x="38" y="120" fill="#00f0ff" font-size="42" font-weight="700">{total}</text><text x="38" y="142" fill="#8d7fb5" font-size="11" letter-spacing="1.5">CONTRIBUIÇÕES</text></g>
<g class="up" style="animation-delay:.4s"><text x="208" y="120" fill="#f4eaff" font-size="42" font-weight="700">{active_days}</text><text x="208" y="142" fill="#8d7fb5" font-size="11" letter-spacing="1.5">DIAS ATIVOS</text></g>
<g class="up" style="animation-delay:.5s"><text x="38" y="205" fill="#ff7ad9" font-size="42" font-weight="700">{streak}</text><text x="38" y="227" fill="#8d7fb5" font-size="11" letter-spacing="1.5">DIAS DE SEQUÊNCIA*</text></g>
<g class="up" style="animation-delay:.6s"><text x="208" y="205" fill="#f4eaff" font-size="28" font-weight="700">{best_day}</text><text x="208" y="227" fill="#8d7fb5" font-size="11" letter-spacing="1.5">DIA MAIS ATIVO</text></g>
<text class="fade" style="animation-delay:1.2s" x="38" y="270" fill="#6f6394" font-size="10">* Sequência contabilizada dentro do mês atual.</text>
<path d="M360 80V250" stroke="#2a1a55"/>
<path d="M386 {base_y - max_h}H1170M386 {base_y - max_h // 2}H1170" stroke="#2a2250" stroke-dasharray="3 6"/>
<path d="M386 {base_y}H1170" stroke="#3a2a7a"/>
<g clip-path="url(#chartClip)">{chart}<rect class="scan" x="-80" y="70" width="80" height="196" fill="url(#beam)"/></g>
<g class="fade" style="animation-delay:1.2s">{ticks}</g>
</g>
</svg>
"""


def main():
    token = (os.environ.get("GH_TOKEN") or "").strip()
    if not token:
        raise SystemExit("Configure o secret GH_TOKEN com um token GitHub de leitura.")
    today = dt.datetime.now(dt.timezone.utc).date()
    calendar = fetch_calendar(token, today)
    OUTPUT.write_text(build_svg(calendar, today), encoding="utf-8")
    print("Calendário atualizado:", calendar["totalContributions"], "contribuições")


if __name__ == "__main__":
    main()
