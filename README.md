# kr-tax-refund-review

한국 개인사업자가 **이미 낸 세금 중 빠진 감면·공제**를 찾아 경정청구를 준비하도록 돕는 AI 에이전트 스킬입니다. Claude Code 등 Agent Skills 형식을 읽는 도구에서 씁니다.

- 필요한 정보와 서류를 **사용자에게 물어서** 받습니다. 스킬 안에는 개인정보나 특정 사업자 정보가 없습니다.
- 종합소득세, 부가가치세, 취득세·재산세, 관세의 감면·공제 후보를 대조합니다.
- 수도권 과밀억제권역 공장의 지방 이전 감면(지방세특례제한법 제80조, 조세특례제한법 제63조) 모듈이 들어 있습니다.
- 결과물: 환급 추정 보고서(보수/중간/최대), 확인할 것과 기관별 요청 서류, 기한표, 경정청구 이유서 초안, 세무사 견적 요청서

## 면책

- 이 스킬은 **세무 대리나 세무 상담이 아닙니다.** 본인 신고 준비를 돕는 도구이며, 결과는 추정입니다.
- 신고·경정청구 여부와 금액은 본인 또는 세무사가 판단하세요. 타인의 세무를 대리하거나 보수를 받고 상담하는 것은 세무사법상 세무사의 업무입니다.
- 세법은 매년 바뀝니다. 참고 문서는 2026년 12월 기준이며, 스킬은 실행할 때 법령 원문을 다시 확인하도록 되어 있습니다.

## 설치

```bash
git clone https://github.com/obmakesomething/kr-tax-refund-review.git
mkdir -p ~/.claude/skills
cp -r kr-tax-refund-review/skills/kr-tax-refund-review ~/.claude/skills/
```

법령 원문 조회에 [korean-law MCP](https://github.com/chrisryugj/korean-law-mcp)처럼 법제처 API를 쓰는 MCP 서버를 함께 쓰면 좋습니다. 없으면 law.go.kr에서 확인하도록 안내합니다.

## 사용 예

> 개인사업자인데 최근 5년 세금 중 환급받을 게 있는지 봐 줘

> 수도권 임차 공장을 지방으로 옮기면서 산 공장 취득세를 감면 없이 냈어. 돌려받을 수 있어?

스킬이 사업 형태, 업종, 사업장 이력, 성실신고확인 여부부터 몇 개씩 묻고, 필요한 자료(신고서 PDF 등)를 요청합니다. 답변과 자료는 사용자 작업 폴더의 `case/`에만 저장됩니다(`.gitignore`에 포함).

## 구성

```
skills/kr-tax-refund-review/
├── SKILL.md                      진행 순서와 규칙
├── references/
│   ├── intake.md                 사용자에게 물을 것, 받을 자료
│   ├── candidates.md             세목별 감면·공제 후보 대조표
│   ├── factory-relocation.md     공장 지방 이전 감면 모듈
│   └── procedure.md              신청 방법, 기한, 역리스크, 세무사 선임
├── scripts/tax_calc.py           최저한세 여유, 취득세 안분·감면, 경정청구 기한 계산
└── assets/                       사건 파일, 보고서, 체크리스트, 이유서, 견적 요청서 템플릿
```

### 계산기 예시

```bash
# 최저한세 여유와 후보 공제 효과
python3 scripts/tax_calc.py room --computed-tax 9000000 --existing-min-tax-items 1700000 \
  --decided-tax 5500000 --candidate 1360000

# 취득세 안분 재현과 감면 환급
python3 scripts/tax_calc.py acq --base 500000000 \
  --item "공장대지,150000000,0.04,y" --item "답,3000000,0.03,n" --item "공장건물,200000000,0.04,y"

# 경정청구 기한
python3 scripts/tax_calc.py deadline --type vat --year 2022 --half 2

# 고지 세금(재산세 등) 이의신청 기한
python3 scripts/tax_calc.py deadline --type objection --notice-date 2026-09-16
```

## 기여

- 새 감면 모듈(예: 창업중소기업, 산업단지)은 `references/`에 파일을 추가하고 SKILL.md에서 연결해 주세요.
- 조문·금액을 고칠 때는 근거 조문과 시행일을 함께 적어 주세요.
- 실제 사건 자료, 개인정보, 사업자 정보는 이슈·PR에 올리지 마세요.

## 라이선스

MIT
