"""
06_risk_work_concentration.py — 위험작업 집중 시간·구역 시각화 → output/fig12_risk_work_concentration.png

지표: 평균 동시 위험작업 수 (작업-시간 / 작업일)
  셀(구역 z, 시각 h) 값 = Σ_활동 [h시~h+1시 중 활동이 진행된 비율] ÷ 23작업일
  · 고위험 일상작업 : 02_daily_work_plan Risk_Level=High, Start~End (12~13시 점심 제외 [가정])
  · 허가작업(추가분): 11_work_permits(고소·화기·굴착; 중량물 양중 포괄허가는 실제 양중기록으로 대체) 08~17시 중 같은 날·세부구역·공정에 High 계획행이 없는 것만 (이중계상 방지)
  · 양중            : 06_lifting_log 완료건 Actual_Start~End, 도착(Target) 세부구역 = 인양물 하부 노출구역 [가정]
  · 하역·타설연결   : 05_delivery_log Unload_Start~End, Delivery_Point 세부구역(B2 지게차 / A4 펌프카)
  오버레이: 10_near_miss_reports 발생시각(●, 건수)
"""
import pandas as pd, numpy as np, os
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, matplotlib.font_manager as fm
from matplotlib.colors import LinearSegmentedColormap

for f in ['NanumGothic.ttf', 'NanumGothicBold.ttf']: fm.fontManager.addfont(f'/usr/share/fonts/truetype/nanum/{f}')
plt.rcParams['font.family'] = 'NanumGothic'; plt.rcParams['axes.unicode_minus'] = False
os.makedirs('output', exist_ok=True)
XL = pd.ExcelFile('data/SCX_NEXT_Analysis_Tables_v1.4.3.xlsx')
NAVY, RED, ORG, BLU, GRN, PUR, GRY = '#1F3A5F', '#C0392B', '#E67E22', '#2E86C1', '#27AE60', '#8E44AD', '#7F8C8D'
HOURS = list(range(7, 17)); LUNCH = 12
ZONES = ['A1', 'A2', 'A3', 'A4', 'B1', 'B2', 'B3', 'C1', 'C2', 'C3', 'D1', 'D2', 'D3']
NAMES = {'A1': '코어·벽체', 'A2': '슬래브·타설면', 'A3': '양중·호이스트', 'A4': '펌프카·레미콘', 'B1': '메인게이트', 'B2': '하역장',
         'B3': '적치장', 'C1': '포디움 외장', 'C2': '커튼월·TC-02', 'C3': '이동식크레인', 'D1': '지하램프', 'D2': 'B2F 설비', 'D3': 'B3F 토목·방수'}
TYPES = [('고위험 일상작업', RED), ('허가작업(추가)', PUR), ('양중', BLU), ('하역·타설연결', ORG)]

wp = XL.parse('02_daily_work_plan'); pt = XL.parse('11_work_permits'); lf = XL.parse('06_lifting_log')
dl = XL.parse('05_delivery_log'); nm = XL.parse('10_near_miss_reports')
DAYS = sorted(wp.Date.astype(str).unique()); ND = len(DAYS)

# ---------- 활동 구간 테이블 ----------
rows = []
def add(kind, date, sz, s, e, ref, lunch=False):
    rows.append(dict(kind=kind, date=str(date)[:10], zone=sz, start=pd.Timestamp(s), end=pd.Timestamp(e), ref=ref, lunch=lunch))

hi = wp[wp.Risk_Level == 'High']
for r in hi.itertuples():
    add('고위험 일상작업', r.Date, r.Subzone, f'{r.Date} {r.Start_Time}', f'{r.Date} {r.End_Time}', f'{r.Task_ID} {r.Task_Name}', True)
hi_keys = set(zip(hi.Date.astype(str), hi.Subzone, hi.Task_ID))
n_perm_dup = 0; n_perm_lift = int((pt.Permit_Type == '중량물 양중').sum())
for r in pt[pt.Permit_Type != '중량물 양중'].itertuples():  # 양중 허가는 일일 포괄허가(08~17) → 실제 양중은 06_lifting_log로 계상
    tasks = str(r.Scope_Task_IDs).split(',')
    if any((str(r.Date)[:10], r.Subzone, t.strip()) in hi_keys for t in tasks): n_perm_dup += 1; continue
    add('허가작업(추가)', r.Date, r.Subzone, r.Start_DateTime, r.End_DateTime, f'{r.Permit_ID} {r.Permit_Type}', True)
for r in lf[lf.Status == '완료'].itertuples():
    add('양중', r.Date, r.Target_Subzone, r.Actual_Start, r.Actual_End, f'{r.Lift_ID} {r.Equipment_ID} {r.Material}')
for r in dl.itertuples():
    add('하역·타설연결', r.Date, r.Delivery_Point_Subzone, r.Unload_Start_Time, r.Unload_End_Time, f'{r.Delivery_ID} {r.Unloading_Method}')
act = pd.DataFrame(rows)
act.to_csv('output/risk_work_intervals.csv', index=False, encoding='utf-8-sig')

# ---------- 시간 슬롯 분해 (활동 × 시각 → 진행 비율) ----------
cells = []
for a in act.itertuples():
    for h in HOURS:
        if a.lunch and h == LUNCH: continue
        hs = pd.Timestamp(f'{a.date} {h:02d}:00'); he = hs + pd.Timedelta(hours=1)
        ov = (min(a.end, he) - max(a.start, hs)).total_seconds() / 3600
        if ov > 0: cells.append(dict(kind=a.kind, date=a.date, zone=a.zone, hour=h, frac=ov))
C = pd.DataFrame(cells)
cube = C.pivot_table(index='zone', columns='hour', values='frac', aggfunc='sum').reindex(index=ZONES, columns=HOURS).fillna(0) / ND
by_kind_hour = C.pivot_table(index='hour', columns='kind', values='frac', aggfunc='sum').reindex(index=HOURS, columns=[t for t, _ in TYPES]).fillna(0) / ND
by_kind_zone = C.pivot_table(index='zone', columns='kind', values='frac', aggfunc='sum').reindex(index=ZONES, columns=[t for t, _ in TYPES]).fillna(0) / ND
cube.round(3).to_csv('output/heat_zone_hour_riskwork.csv', encoding='utf-8-sig')

# 근접오차: 아차사고 시각
nm['dt'] = pd.to_datetime(nm.Occurrence_DateTime); nm['hour'] = nm.dt.dt.hour
nm_cnt = nm.groupby(['Subzone', 'hour']).size()

# 정렬: 구역 총량 내림차순
order = cube.sum(axis=1).sort_values(ascending=False).index.tolist()
cube_o = cube.loc[order]; bkz = by_kind_zone.loc[order]

# 시간 집중형 작업(양중·하역) 일자×시각 — 분 단위 동시작업
T = C[C.kind.isin(['양중', '하역·타설연결'])]
dh = T.pivot_table(index='date', columns='hour', values='frac', aggfunc='sum').reindex(index=DAYS, columns=HOURS).fillna(0)
pour_days = sorted(dl[dl.Delivery_Point_Subzone == 'A4'].Date.astype(str).str[:10].unique())

# 핫스팟: 구역별 피크 시간대 (구역 최댓값의 90% 이상인 연속 시간대) + 동일 구역·시각 2종 이상 위험활동 중첩일
hot = cube.stack().rename('v').reset_index().sort_values('v', ascending=False)
hot['nm'] = [nm_cnt.get((z, h), 0) for z, h in zip(hot.zone, hot.hour)]
hot.round(3).to_csv('output/riskwork_hotspots.csv', index=False, encoding='utf-8-sig')
ov = C.groupby(['date', 'zone', 'hour']).agg(n=('frac', 'size'), k=('kind', 'nunique')).reset_index()
ov_days = ov[ov.n >= 2].groupby('zone').date.nunique()
def bands(hs):
    out, cur = [], [hs[0]]
    for h in hs[1:]:
        if HOURS.index(h) == HOURS.index(cur[-1]) + 1 or (cur[-1] == 11 and h == 13): cur.append(h)
        else: out.append(cur); cur = [h]
    out.append(cur); return ', '.join(f'{b[0]:02d}~{b[-1] + 1:02d}시' for b in out)
top_rows = []
for z in order[:10]:
    row = cube.loc[z]; pk = [h for h in HOURS if row[h] >= row.max() * .9 and row[h] > 0]
    kz = by_kind_zone.loc[z]; dom = ' · '.join(f'{k} {kz[k] / kz.sum() * 100:.0f}%' for k, _ in TYPES if kz[k] / kz.sum() >= .1)
    top_rows.append(dict(zone=z, peak=bands(pk), vmax=row.max(), total=row.sum(), ovd=int(ov_days.get(z, 0)), nm=int((nm.Subzone == z).sum()), dom=dom))
top = pd.DataFrame(top_rows)
top.to_csv('output/riskwork_zone_peaks.csv', index=False, encoding='utf-8-sig')

# ======================= 그림 =======================
cmap = LinearSegmentedColormap.from_list('rw', ['#FFFFFF', '#FDEBD0', '#F5B041', '#E74C3C', '#78281F'])
fig = plt.figure(figsize=(17, 12.5))
gs = fig.add_gridspec(3, 3, height_ratios=[0.9, 4.2, 2.1], width_ratios=[5.2, 1.3, 4.2], hspace=0.45, wspace=0.08)

# (a) 상단: 시간대별 구성
axT = fig.add_subplot(gs[0, 0]); bot = np.zeros(len(HOURS)); x = np.arange(len(HOURS))
for k, c in TYPES:
    axT.bar(x, by_kind_hour[k].values, .72, bottom=bot, color=c, label=k, alpha=.9); bot += by_kind_hour[k].values
for i, v in enumerate(bot): axT.text(i, v + .2, f'{v:.1f}', ha='center', fontsize=8, color=NAVY, weight='bold')
axT.set_xlim(-.5, len(HOURS) - .5); axT.set_xticks([]); axT.set_ylim(0, bot.max() * 1.3); axT.set_ylabel('현장 전체', fontsize=8.5)
axT.spines[['top', 'right']].set_visible(False)
axT.legend(ncol=4, fontsize=8, loc='upper center', bbox_to_anchor=(.5, 1.42), frameon=False)
axT.set_title('(a) 구역×시각 위험작업 집중도 — 평균 동시 위험작업 수 (작업일당)', loc='left', weight='bold', color=NAVY, fontsize=12, pad=26)

# (b) 메인 히트맵
axH = fig.add_subplot(gs[1, 0]); vmax = cube_o.values.max()
im = axH.imshow(cube_o.values, cmap=cmap, aspect='auto', vmin=0, vmax=vmax)
axH.set_xticks(x); axH.set_xticklabels([f'{h:02d}시' for h in HOURS])
axH.set_yticks(range(len(order))); axH.set_yticklabels([f'{z} {NAMES[z]}' for z in order], fontsize=9.5)
for i, z in enumerate(order):
    for j, h in enumerate(HOURS):
        v = cube_o.iloc[i, j]
        if v >= .05: axH.text(j, i, f'{v:.1f}', ha='center', va='center', fontsize=8, color='white' if v > vmax * .55 else '#222')
        n = nm_cnt.get((z, h), 0)
        if n: axH.scatter(j + .33, i - .28, s=55 + 45 * n, facecolor='none', edgecolor=NAVY, lw=1.8, zorder=5); axH.text(j + .33, i - .28, n, ha='center', va='center', fontsize=7, color=NAVY, weight='bold', zorder=6)
axH.axvline(x=HOURS.index(LUNCH), color=GRY, lw=14, alpha=.12)
axH.text(HOURS.index(LUNCH), len(order) - .45, '점심', ha='center', va='bottom', fontsize=8, color=GRY)
for j0, j1, lbl in [(2, 4, '오전 반입창 09~11'), (7, 9, '오후 반입창 14~16')]:
    axH.add_patch(plt.Rectangle((j0 - .5, -.5), j1 - j0, len(order), fill=False, ec=ORG, lw=1.6, ls='--'))
    axH.text((j0 + j1 - 1) / 2, 1.012, lbl, transform=axH.get_xaxis_transform(), ha='center', va='bottom', fontsize=8, color=ORG, weight='bold')
for z, h in hot.drop_duplicates('zone').head(5)[['zone', 'hour']].values:
    axH.add_patch(plt.Rectangle((HOURS.index(h) - .5, order.index(z) - .5), 1, 1, fill=False, ec=NAVY, lw=2.4))
axH.set_xlabel('시각 (h시~h+1시)  ·  ○숫자 = 아차사고 건수  ·  굵은 테두리 = 구역별 최고셀 Top5', fontsize=8.5, loc='left')

# (c) 우측: 구역별 구성
axR = fig.add_subplot(gs[1, 1], sharey=axH); left = np.zeros(len(order))
for k, c in TYPES:
    axR.barh(range(len(order)), bkz[k].values, .7, left=left, color=c, alpha=.9); left += bkz[k].values
for i, v in enumerate(left): axR.text(v + .1, i, f'{v:.1f}', va='center', fontsize=8, color=NAVY, weight='bold')
axR.set_xlim(0, left.max() * 1.35); axR.tick_params(labelleft=False); axR.spines[['top', 'right']].set_visible(False)
axR.set_xlabel('구역 합계\n(작업-시간/일)', fontsize=8.5)
cax = axH.inset_axes([0.62, -0.125, 0.38, 0.02]); cb = plt.colorbar(im, cax=cax, orientation='horizontal'); cb.ax.tick_params(labelsize=7)
cax.text(-0.02, 0.5, '평균 동시 위험작업 수', transform=cax.transAxes, ha='right', va='center', fontsize=8)

# (d) 우상: 일자×시각 (시간 집중형 작업)
axD = fig.add_subplot(gs[0:2, 2])
im2 = axD.imshow(dh.values, cmap='Blues', aspect='auto', vmin=0)
axD.set_xticks(x); axD.set_xticklabels([f'{h}' for h in HOURS], fontsize=8.5)
dl_lbl = [f"{d[5:]}({'월화수목금토일'[pd.Timestamp(d).dayofweek]})" for d in DAYS]
axD.set_yticks(range(ND)); axD.set_yticklabels(dl_lbl, fontsize=8)
for i, d in enumerate(DAYS):
    if d in pour_days:
        axD.get_yticklabels()[i].set_color(RED); axD.get_yticklabels()[i].set_fontweight('bold')
    for j in range(len(HOURS)):
        v = dh.iloc[i, j]
        if v >= .5: axD.text(j, i, f'{v:.1f}', ha='center', va='center', fontsize=6.8, color='white' if v > dh.values.max() * .55 else '#222')
for r in nm.itertuples():
    d = r.dt.strftime('%Y-%m-%d')
    if d in DAYS and r.hour in HOURS: axD.scatter(HOURS.index(r.hour) + (r.dt.minute / 60 - .5), DAYS.index(d), marker='x', s=40, color=RED, lw=1.8, zorder=5)
axD.set_xlabel('시각(시)  ·  × = 아차사고 발생시각  ·  빨간 날짜 = A4 레미콘 연속타설일', fontsize=8.5)
axD.set_title('(b) 일자×시각 — 양중·하역·타설연결 동시진행 (작업-시간)', loc='left', weight='bold', color=NAVY, fontsize=12)
cb2 = plt.colorbar(im2, ax=axD, fraction=.04, pad=.02); cb2.ax.tick_params(labelsize=7.5)

# (e) 하단: 핫스팟 Top 10 표
axB = fig.add_subplot(gs[2, :]); axB.axis('off')
axB.set_title('(c) 위험작업 집중 구역 Top 10 — 구역별 피크 시간대·중첩일·구성', loc='left', weight='bold', color=NAVY, fontsize=12)
tbl_rows = [[i + 1, f'{r.zone} {NAMES[r.zone]}', r.peak, f'{r.vmax:.2f}', f'{r.total:.1f}', r.ovd, r.nm if r.nm else '-', r.dom] for i, r in enumerate(top.itertuples())]
tb = axB.table(cellText=tbl_rows, colLabels=['순위', '구역', '피크 시간대(최대의 90%↑)', '피크 동시\n위험작업', '일 합계\n(작업-시간)', '2건↑ 중첩\n발생일', '아차사고\n(10월)', '위험작업 구성비'],
               colWidths=[.04, .15, .17, .08, .08, .08, .07, .33], loc='upper center', cellLoc='center')
tb.auto_set_font_size(False); tb.set_fontsize(9); tb.scale(1, 1.55)
for (rr, cc), cell in tb.get_celld().items():
    cell.set_edgecolor('#D5D8DC')
    if rr == 0: cell.set_facecolor(NAVY); cell.get_text().set_color('white'); cell.get_text().set_weight('bold')
    elif rr <= 3: cell.set_facecolor('#FDEDEC')

fig.suptitle('위험작업 집중 시간·구역 분석 — 2026.10.05~10.31 (23작업일)', fontsize=16, weight='bold', color=NAVY, y=.995)
fig.text(.01, .008, '지표 = Σ(활동별 해당 1시간 중 진행비율) ÷ 23작업일. 고위험 일상작업 = 02_daily_work_plan Risk_Level=High(Start~End, 12시 점심 제외 [가정]) · '
         f'허가작업(추가) = 11_work_permits 고소·화기·굴착 중 동일 날짜·구역·공정 High 계획행이 없는 건(중복 {n_perm_dup}건 제외, 양중 포괄허가 {n_perm_lift}건은 실제 양중으로 대체) · \n'
         '양중 = 06_lifting_log 완료 99건 Actual 시각, 도착 세부구역(인양물 하부 노출) [가정] · 하역·타설연결 = 05_delivery_log Unload 시각(B2 지게차/A4 펌프카) · 아차사고 = 10_near_miss_reports. 교육용 가상 데이터.',
         fontsize=7.8, color=GRY)
plt.savefig('output/fig12_risk_work_concentration.png', dpi=150, bbox_inches='tight'); plt.close()

# ---------- 요약 출력 ----------
print(f'활동 {len(act)}건 (유형별: {act.kind.value_counts().to_dict()}), 허가 중복제외 {n_perm_dup}')
print('시간대 합계:', by_kind_hour.sum(axis=1).round(2).to_dict())
print('구역 합계:', cube.sum(axis=1).sort_values(ascending=False).round(2).to_dict())
print(top.to_string(index=False))
print('일자 최다:', dh.sum(axis=1).sort_values(ascending=False).head(5).round(2).to_dict())
print('saved output/fig12_risk_work_concentration.png')
