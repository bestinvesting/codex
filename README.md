# YouTube Shorts용 낙폭 이벤트 분석 스크립트

유튜브 숏츠 콘텐츠 제작에 바로 쓸 수 있도록, 아래 결과를 자동 생성합니다.

- Table1: **1일 최대 낙폭 이벤트 Top10**
- Table2: **2일 최대 낙폭 이벤트 Top10**
- 각 이벤트 이후 **다음날(+1D), 5일(+5D), 10일(+10D)** 수익률
- 평균 수익률, 표준편차, t-통계량 등 통계 요약
- 결과를 이미지 표(`.svg`) + CSV로 저장

## 실행 방법

```bash
# 온라인 데이터(Yahoo Finance)
python3 shorts_drop_analysis.py --ticker ^KS11 --start 2000-01-01 --outdir outputs

# 네트워크 제한 환경: 샘플 데이터 생성 후 분석
python3 shorts_drop_analysis.py --make-sample-csv sample_prices.csv
python3 shorts_drop_analysis.py --input-csv sample_prices.csv --outdir outputs
```

## 출력 파일

- `outputs/table1_1day_drop_top10.svg`
- `outputs/table2_2day_drop_top10.svg`
- `outputs/table1_1day_drop_top10.csv`
- `outputs/table2_2day_drop_top10.csv`
- `outputs/table1_1day_drop_summary.csv`
- `outputs/table2_2day_drop_summary.csv`

기본 티커는 코스피 지수(`^KS11`)이며, `--ticker`로 미국 지수/종목으로 변경 가능합니다.

> 참고: 표준 라이브러리만 사용하도록 작성되어 별도 패키지 설치가 필요 없습니다.
