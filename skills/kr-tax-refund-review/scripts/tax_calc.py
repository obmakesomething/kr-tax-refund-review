#!/usr/bin/env python3
"""한국 개인사업자 환급 점검용 계산기 (표준 라이브러리만 사용).

하위 명령
  room      종합소득세 최저한세 여유와 후보 공제의 당해 사용액·이월액·환급 추정
  acq       취득세 과세표준 안분 재현과 감면 환급 추정
  deadline  경정청구·이의신청 기한 계산

모든 결과는 추정이다. 세율·비율은 작성 기준(2026-12) 값이며 귀속연도 원문으로 확인해야 한다.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys

# 조특법 §132② 거주자 최저한세: 산출세액 3천만 원 이하분 35%, 초과분 45%
MIN_TAX_BRACKET = 30_000_000
MIN_TAX_LOW = 0.35
MIN_TAX_HIGH = 0.45


def won(x: float) -> str:
    return f"{round(x):,}원"


def minimum_tax(computed_tax: float) -> float:
    low = min(computed_tax, MIN_TAX_BRACKET)
    high = max(computed_tax - MIN_TAX_BRACKET, 0)
    return low * MIN_TAX_LOW + high * MIN_TAX_HIGH


# ---------------------------------------------------------------- room
def cmd_room(a: argparse.Namespace) -> None:
    ct = a.computed_tax
    mt = minimum_tax(ct)
    drop = a.drop_min_tax_reduction
    existing = a.existing_min_tax_items - drop
    if existing < 0:
        sys.exit("--drop-min-tax-reduction 이 기존 최저한세 대상 감면·공제보다 큽니다.")
    room = max(0.0, ct - mt - existing)
    base_tax = a.decided_tax + drop  # 기존 감면을 뺀 뒤의 세액
    cap = a.decided_tax

    cand = sum(a.candidate or [])
    outside = sum(a.candidate_outside or [])

    # 감면(최저한세 밖)을 먼저, 세액공제(최저한세 대상)를 나중에 적용
    used_out = min(outside, base_tax)
    used_in = min(cand, room, base_tax - used_out)
    carry = cand - used_in
    new_decided = base_tax - used_out - used_in
    reduced = a.decided_tax - new_decided  # 결정세액 감소분(음수면 오히려 증가)

    nt_extra = used_in * a.nongteuk + used_out * a.nongteuk_outside
    nat = reduced - nt_extra
    local = reduced * a.local_rate

    print("[최저한세 여유]")
    print(f"  산출세액                {won(ct)}")
    print(f"  최저한세(35%/45%)       {won(mt)}")
    print(f"  기존 최저한세 대상 감면·공제 {won(a.existing_min_tax_items)}")
    print(f"  최저한세 대상 추가 여유   {won(room)}")
    print(f"  결정세액(환급 상한)       {won(cap)}")
    if drop:
        print(f"  빼는 기존 감면           {won(drop)} → 기존 감면 제외 세액 {won(base_tax)}")
    if cand or outside or drop:
        print("[후보 적용]")
        if outside:
            print(f"  최저한세 밖 후보   {won(outside)} → 당해 사용 {won(used_out)}")
        if cand:
            print(f"  최저한세 대상 후보 {won(cand)} → 당해 사용 {won(used_in)}, 이월 {won(carry)}")
        print(f"  새 결정세액        {won(new_decided)} (기존 {won(cap)})")
        if reduced < 0:
            print("  ※ 바꾼 조합이 기존보다 불리해요. 이 조합은 쓰지 마세요.")
        print(f"  국세 순환급(농특세 {a.nongteuk:.0%} 차감) {won(nat)}")
        print(f"  지방소득세({a.local_rate:.0%})          {won(local)}")
        print(f"  합계 추정                       {won(nat + local)}")
    print("※ 최저한세율·농특세 여부는 귀속연도 원문으로 확인하세요. 기존 감면을 바꾸는 경우(예: §7→§63)는 --drop-min-tax-reduction 을 쓰세요. 택일 관계는 조합마다 따로 실행해 비교하세요.")


# ---------------------------------------------------------------- acq
def parse_item(s: str):
    parts = [p.strip() for p in s.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError(f"--item 형식은 '이름,시가표준액,세율,y/n' 입니다: {s}")
    name, value, rate, elig = parts
    if elig.lower() not in ("y", "n"):
        raise argparse.ArgumentTypeError(f"감면대상은 y 또는 n: {s}")
    return name, float(value), float(rate), elig.lower() == "y"


def cmd_acq(a: argparse.Namespace) -> None:
    items = a.item
    total_value = sum(v for _, v, _, _ in items)
    if total_value <= 0:
        sys.exit("시가표준액 합계가 0입니다.")

    ratio = 1.0
    if a.old_value is not None and a.new_value:
        ratio = min(1.0, a.old_value / a.new_value)

    rows = []
    tot_acq = tot_edu = tot_nt = 0.0
    refund_acq = refund_edu = refund_nt = 0.0
    for name, value, rate, elig in items:
        base = a.base * value / total_value
        acq = base * rate
        edu = base * max(rate - 0.02, 0) * a.edu_factor  # 지방교육세: (세율-2%)×20%
        nt = base * a.nt_std_rate * 0.10                 # 취득세분 농특세: 표준세율 2%×10%
        tot_acq += acq
        tot_edu += edu
        tot_nt += nt
        if elig:
            k = ratio * a.reduction
            refund_acq += acq * k
            refund_edu += edu * k
            refund_nt += nt * k
        rows.append((name, value, base, rate, elig, acq, edu, nt))

    reduction_nt = refund_acq * a.reduction_nongteuk  # 감면분 농특세(비과세면 0)
    refund = refund_acq + refund_edu + refund_nt - reduction_nt

    print("[과세표준 안분과 납부액 재현]")
    print(f"{'물건':<12}{'시가표준액':>16}{'안분 과세표준':>16}{'세율':>7}{'감면':>5}{'취득세':>14}{'지방교육세':>13}{'농특세':>12}")
    for name, value, base, rate, elig, acq, edu, nt in rows:
        print(f"{name:<12}{value:>16,.0f}{base:>16,.0f}{rate:>7.2%}{'O' if elig else '-':>5}{acq:>14,.0f}{edu:>13,.0f}{nt:>12,.0f}")
    print(f"{'합계':<12}{total_value:>16,.0f}{a.base:>16,.0f}{'':>12}{tot_acq:>14,.0f}{tot_edu:>13,.0f}{tot_nt:>12,.0f}")
    print(f"  재현 합계 {won(tot_acq + tot_edu + tot_nt)} → 영수증과 다르면 세율·물건 목록부터 확인하세요(끝수 차이 수 원은 정상).")

    print("[감면 환급 추정]")
    print(f"  감면율 {a.reduction:.0%}, 초과액 비율 {ratio:.1%}")
    print(f"  취득세 {won(refund_acq)} + 지방교육세 {won(refund_edu)} + 농특세 {won(refund_nt)}"
          + (f" − 감면분 농특세 {won(reduction_nt)}" if reduction_nt else ""))
    print(f"  환급 추정 합계 {won(refund)}")
    if not a.reduction_nongteuk:
        print("※ 감면분 농특세를 비과세로 계산했어요. 해당 감면이 비과세 목록에 없으면 --reduction-nongteuk 0.2")
    print("※ 지방교육세·농특세 식은 일반 유상취득 기준 단순화예요. 주택·중과 등은 원문으로 다시 계산하세요.")


# ---------------------------------------------------------------- deadline
def next_business_day(d: dt.date) -> dt.date:
    while d.weekday() >= 5:  # 토·일 (공휴일은 직접 확인)
        d += dt.timedelta(days=1)
    return d


def add_years(d: dt.date, n: int) -> dt.date:
    try:
        return d.replace(year=d.year + n)
    except ValueError:  # 2월 29일
        return d.replace(year=d.year + n, day=28)


def cmd_deadline(a: argparse.Namespace) -> None:
    t = a.type
    if t == "income":
        if a.year is None:
            sys.exit("--year 필요")
        filing = dt.date(a.year + 1, 6, 30) if a.sincere else dt.date(a.year + 1, 5, 31)
        label = f"{a.year} 귀속 종합소득세" + (" (성실신고확인)" if a.sincere else "")
        years = 5
    elif t == "vat":
        if a.year is None or a.half not in (1, 2):
            sys.exit("--year 와 --half 1|2 필요")
        filing = dt.date(a.year, 7, 25) if a.half == 1 else dt.date(a.year + 1, 1, 25)
        label = f"{a.year}년 {a.half}기 부가가치세(개인 확정신고)"
        years = 5
    elif t == "acq":
        if not a.acq_date:
            sys.exit("--acq-date 필요")
        acq = dt.date.fromisoformat(a.acq_date)
        filing = acq + dt.timedelta(days=60)
        if a.registration_date:
            reg = dt.date.fromisoformat(a.registration_date)
            filing = min(filing, reg)
        label = f"취득세 (취득일 {acq})"
        years = 5
    elif t == "objection":
        if not a.notice_date:
            sys.exit("--notice-date 필요 (고지서를 받은 날)")
        notice = dt.date.fromisoformat(a.notice_date)
        today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
        due = next_business_day(notice + dt.timedelta(days=90))
        left = (due - today).days
        print(f"[고지 세금 이의신청 (고지서 받은 날 {notice})]")
        print(f"  이의신청 기한 {due}  (오늘 {today} 기준 {left}일 {'남음' if left >= 0 else '지남'})")
        print("※ 90일째가 토·일이면 다음 날로 미뤘어요. 공휴일은 직접 확인하세요. 받은 날이 불확실하면 더 이른 날로 보세요.")
        return
    elif t == "customs-fta":
        if not a.clearance_date:
            sys.exit("--clearance-date 필요")
        filing = dt.date.fromisoformat(a.clearance_date)
        label = "관세 FTA 사후적용 (수리일 기준)"
        years = 1
    else:
        sys.exit("알 수 없는 --type")

    filing_adj = next_business_day(filing)
    claim = next_business_day(add_years(filing_adj, years))
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    left = (claim - today).days

    print(f"[{label}]")
    if t != "customs-fta":
        print(f"  법정신고기한 {filing_adj}" + (" (주말 순연)" if filing_adj != filing else ""))
    print(f"  경정청구 기한 {claim}  (오늘 {today} 기준 {left}일 {'남음' if left >= 0 else '지남'})")
    print("※ 토·일은 다음 날로 미뤘어요. 공휴일은 반영하지 않았으니 기한 근처면 달력으로 확인하세요.")


# ---------------------------------------------------------------- main
def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("room", help="최저한세 여유와 후보 공제 환급 추정")
    r.add_argument("--computed-tax", type=float, required=True, help="감면 전 산출세액")
    r.add_argument("--existing-min-tax-items", type=float, default=0, help="이미 받은 최저한세 대상 감면·공제 합계")
    r.add_argument("--decided-tax", type=float, required=True, help="결정세액(낸 세금, 환급 상한)")
    r.add_argument("--drop-min-tax-reduction", type=float, default=0, help="다른 감면으로 바꾸려고 빼는 기존 최저한세 대상 감면액(예: §7)")
    r.add_argument("--candidate", type=float, action="append", help="최저한세 대상 후보 공제액(여러 번 가능)")
    r.add_argument("--candidate-outside", type=float, action="append", help="최저한세 밖 후보 감면·공제액")
    r.add_argument("--nongteuk", type=float, default=0.2, help="최저한세 대상 후보의 농특세율(기본 0.2)")
    r.add_argument("--nongteuk-outside", type=float, default=0.0, help="최저한세 밖 후보의 농특세율(기본 0)")
    r.add_argument("--local-rate", type=float, default=0.1, help="지방소득세 비율(기본 0.1)")
    r.set_defaults(func=cmd_room)

    q = sub.add_parser("acq", help="취득세 안분 재현과 감면 환급")
    q.add_argument("--base", type=float, required=True, help="전체 과세표준(취득가액)")
    q.add_argument("--item", type=parse_item, action="append", required=True,
                   help="'이름,시가표준액,취득세율,감면대상y/n' (예: '공장건물,200000000,0.04,y')")
    q.add_argument("--reduction", type=float, default=0.85, help="감면율(기본 0.85, 최소납부세제 반영)")
    q.add_argument("--old-value", type=float, help="종전 공장 시가표준액(초과액 과세 비교용)")
    q.add_argument("--new-value", type=float, help="새 공장 감면대상 시가표준액")
    q.add_argument("--reduction-nongteuk", type=float, default=0.0, help="감면분 농특세율(비과세면 0, 아니면 0.2)")
    q.add_argument("--edu-factor", type=float, default=0.2, help="지방교육세 계수(기본 0.2)")
    q.add_argument("--nt-std-rate", type=float, default=0.02, help="농특세 계산용 표준세율(기본 0.02)")
    q.set_defaults(func=cmd_acq)

    d = sub.add_parser("deadline", help="경정청구 기한")
    d.add_argument("--type", choices=["income", "vat", "acq", "customs-fta", "objection"], required=True)
    d.add_argument("--notice-date", help="고지서를 받은 날(objection)")
    d.add_argument("--year", type=int, help="귀속연도 또는 과세연도")
    d.add_argument("--half", type=int, help="부가세 1 또는 2기")
    d.add_argument("--sincere", action="store_true", help="성실신고확인 대상(6/30)")
    d.add_argument("--acq-date", help="취득일 YYYY-MM-DD")
    d.add_argument("--registration-date", help="등기·등록 신청일(60일 전이면 이 날이 신고기한)")
    d.add_argument("--clearance-date", help="수입신고 수리일")
    d.add_argument("--today", help="기준일(기본 오늘)")
    d.set_defaults(func=cmd_deadline)

    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
