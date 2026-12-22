import re
from collections import Counter

import pandas as pd

from db_config import get_connection

from pathlib import Path

def load_reviews():
    query = """
    SELECT
        id,
        user_id,
        review,
        recommend,
        likes,
        funny,
        playtime,
        created_at
    FROM reviews
    ORDER BY id ASC
    """

    if get_connection is not None:
        try:
            conn = get_connection()
            df = pd.read_sql(query, conn)
            conn.close()
            print("DB 데이터 조회 완료")
            return df
        except Exception as e:
            print("DB 조회 실패, CSV 파일로 대체")
            print("오류 내용:", e)

    df = pd.read_csv("data/raw/steam_reviews_analysis.csv")
    print("CSV 데이터 조회 완료")
    return df


# 데이터 불러오기
df = load_reviews()

# 분석에 필요한 파생 변수 생성
df["recommend"] = df["recommend"].astype(int)
df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce")
df["review_length"] = df["review"].astype(str).str.len()
df["playtime_hours"] = (df["playtime"] / 60).round(1)
df["created_date"] = df["created_at"].dt.date

# 전체 데이터 규모 확인
print("\n전체 데이터 규모")
print("전체 리뷰 수:", len(df))
print("고유 사용자 수:", df["user_id"].nunique())
print("수집 기간:", df["created_at"].min(), "~", df["created_at"].max())

# 결측치 확인
print("\n결측치 확인")
print(df[["id", "user_id", "review", "recommend", "likes", "funny", "playtime", "created_at"]].isnull().sum())

# 추천 여부 분포
recommend_count = df["recommend"].value_counts().sort_index()
recommend_ratio = (df["recommend"].value_counts(normalize=True).sort_index() * 100).round(2)

recommend_summary = pd.DataFrame({
    "구분": ["비추천", "추천"],
    "리뷰 수": [recommend_count.get(0, 0), recommend_count.get(1, 0)],
    "비율(%)": [recommend_ratio.get(0, 0), recommend_ratio.get(1, 0)]
})

print("\n추천 여부 분포")
print(recommend_summary)

# 수치형 데이터 기초 통계
numeric_summary = df[["likes", "funny", "playtime", "playtime_hours", "review_length"]].describe().round(2)

print("\n수치형 데이터 기초 통계")
print(numeric_summary)

# 작성일 기준 리뷰 수
daily_review_count = df.groupby("created_date").size().reset_index(name="review_count")
daily_review_count = daily_review_count.sort_values(by="created_date")

print("\n날짜별 리뷰 수 상위 10개")
print(daily_review_count.sort_values(by="review_count", ascending=False).head(10))

# 좋아요 수 상위 리뷰
top_likes = df.sort_values(by="likes", ascending=False).head(10)

print("\n좋아요 수 상위 10개 리뷰")
print(top_likes[["id", "review", "recommend", "likes", "funny", "playtime_hours", "created_at"]])

# 플레이 시간이 긴 사용자 리뷰
top_playtime = df.sort_values(by="playtime", ascending=False).head(10)

print("\n플레이 시간이 긴 사용자 리뷰 상위 10개")
print(top_playtime[["id", "review", "recommend", "likes", "funny", "playtime_hours", "created_at"]])

# 분석 결과 저장
recommend_summary.to_csv("data/results/recommend_summary.csv", index=False, encoding="utf-8-sig")
numeric_summary.to_csv("data/results/numeric_summary.csv", encoding="utf-8-sig")
daily_review_count.to_csv("data/results/daily_review_count.csv", index=False, encoding="utf-8-sig")
top_likes.to_csv("data/results/top_likes.csv", index=False, encoding="utf-8-sig")
top_playtime.to_csv("data/results/top_playtime.csv", index=False, encoding="utf-8-sig")

print("\n기초 통계 분석 결과 저장 완료")

df["recommend_label"] = df["recommend"].map({
    1: "추천",
    0: "비추천"
})

df["has_likes"] = df["likes"] >= 1
df["has_funny"] = df["funny"] >= 1


recommend_group_summary = []

for label in ["추천", "비추천"]:
    group = df[df["recommend_label"] == label]

    if len(group) == 0:
        continue

    recommend_group_summary.append({
        "구분": label,
        "리뷰 수": len(group),

        "좋아요 평균": round(group["likes"].mean(), 2),
        "좋아요 중앙값": round(group["likes"].median(), 2),
        "좋아요 최댓값": group["likes"].max(),
        "좋아요 1개 이상 비율(%)": round(
            group["has_likes"].mean() * 100, 2
        ),

        "재미 평가 평균": round(group["funny"].mean(), 2),
        "재미 평가 중앙값": round(group["funny"].median(), 2),
        "재미 평가 최댓값": group["funny"].max(),
        "재미 평가 1개 이상 비율(%)": round(
            group["has_funny"].mean() * 100, 2
        ),

        "플레이 시간 평균(시간)": round(
            group["playtime_hours"].mean(), 2
        ),
        "플레이 시간 중앙값(시간)": round(
            group["playtime_hours"].median(), 2
        ),
        "플레이 시간 최댓값(시간)": round(
            group["playtime_hours"].max(), 2
        ),

        "리뷰 길이 평균(자)": round(
            group["review_length"].mean(), 2
        ),
        "리뷰 길이 중앙값(자)": round(
            group["review_length"].median(), 2
        ),
        "리뷰 길이 최댓값(자)": group["review_length"].max()
    })


recommend_group_summary = pd.DataFrame(
    recommend_group_summary
)

print("\n추천 여부 기반 사용자 반응 분석")
print(recommend_group_summary.to_string(index=False))


representative_reviews = []

for label in ["추천", "비추천"]:
    group = df[df["recommend_label"] == label]

    top_reviews = (
        group
        .sort_values(
            by=["likes", "review_length"],
            ascending=[False, False]
        )
        .head(5)
    )

    representative_reviews.append(
        top_reviews[
            [
                "id",
                "recommend_label",
                "review",
                "likes",
                "funny",
                "playtime_hours",
                "review_length",
                "created_at"
            ]
        ]
    )


representative_reviews = pd.concat(
    representative_reviews,
    ignore_index=True
)


print("\n추천/비추천 대표 리뷰")
print(representative_reviews.to_string(index=False))


recommend_group_summary.to_csv(
    "data/results/recommend_group_summary.csv",
    index=False,
    encoding="utf-8-sig"
)

representative_reviews.to_csv(
    "data/results/recommend_group_representative_reviews.csv",
    index=False,
    encoding="utf-8-sig"
)

print("\n추천 여부 기반 사용자 반응 분석 완료")

stopwords = {
    "그리고", "하지만", "그러나", "그래서",
    "그런데", "또한",

    "정말", "너무", "진짜", "그냥",
    "약간", "매우", "조금",

    "이게", "이건", "이거",
    "저게", "저건", "저거",

    "제가", "나는", "저는",
    "너는", "우리는",

    "것을", "것이", "것은", "것도",
    "대한", "대해",

    "때문", "때문에",
    "경우", "정도", "부분", "느낌",

    "게임", "게임을", "게임이",
    "게임은", "게임도", "게임의",

    "하는", "하다", "하고",
    "하면", "해서", "했다",

    "있는", "있다", "있고",
    "없는", "없다",

    "같은", "같다",

    "좋은", "좋다", "좋아요",

    "the", "and", "for", "this",
    "that", "with", "you",
    "are", "but", "not",
    "was", "have", "has", "game"
}


def tokenize_review(text):
    text = str(text).lower()

    tokens = re.findall(
        r"[가-힣]{2,}|[a-zA-Z]{2,}|\d{2,}",
        text
    )

    tokens = [
        token
        for token in tokens
        if token not in stopwords
    ]

    return tokens


frequency_counter = Counter()
document_counter = Counter()


for review in df["review"]:
    tokens = tokenize_review(review)

    frequency_counter.update(tokens)

    document_counter.update(set(tokens))


keyword_result = []

for keyword, frequency in frequency_counter.most_common():

    document_count = document_counter[keyword]

    keyword_result.append({
        "keyword": keyword,
        "frequency": frequency,
        "document_count": document_count,
        "document_ratio(%)": round(
            document_count / len(df) * 100, 2
        )
    })


keyword_df = pd.DataFrame(keyword_result)


print("\n리뷰 텍스트 기반 키워드 빈도 분석")

print(
    keyword_df
    .head(50)
    .to_string(index=False)
)


keyword_df.to_csv(
    "data/results/keyword_frequency.csv",
    index=False,
    encoding="utf-8-sig"
)

keyword_df.head(50).to_csv(
    "data/results/keyword_top.csv",
    index=False,
    encoding="utf-8-sig"
)

print("\n리뷰 텍스트 기반 키워드 빈도 분석 완료")


def analyze_group_keywords(group, label):
    frequency_counter = Counter()
    document_counter = Counter()

    for review in group["review"].fillna(""):
        tokens = tokenize_review(review)

        frequency_counter.update(tokens)
        document_counter.update(set(tokens))

    keyword_result = []
    total_reviews = len(group)

    for keyword, frequency in frequency_counter.most_common():
        document_count = document_counter[keyword]

        keyword_result.append({
            "keyword": keyword,
            "frequency": frequency,
            "document_count": document_count,
            "document_ratio(%)": round(
                document_count / total_reviews * 100, 2
            )
        })

    result_df = pd.DataFrame(
        keyword_result,
        columns=[
            "keyword",
            "frequency",
            "document_count",
            "document_ratio(%)"
        ]
    )

    print(f"\n{label} 리뷰 주요 키워드")
    print(result_df.head(20).to_string(index=False))

    return result_df


positive_reviews = df[df["recommend"] == 1]
negative_reviews = df[df["recommend"] == 0]

print("\n긍정 리뷰와 부정 리뷰의 키워드 비교 분석")
print("추천 리뷰 수:", len(positive_reviews))
print("비추천 리뷰 수:", len(negative_reviews))

positive_keywords = analyze_group_keywords(
    positive_reviews, "추천"
)

negative_keywords = analyze_group_keywords(
    negative_reviews, "비추천"
)

keyword_comparison = pd.merge(
    positive_keywords,
    negative_keywords,
    on="keyword",
    how="outer",
    suffixes=("_positive", "_negative")
).fillna(0)

keyword_comparison["ratio_difference"] = (
    keyword_comparison["document_ratio(%)_negative"]
    - keyword_comparison["document_ratio(%)_positive"]
).round(2)

negative_feature_keywords = (
    keyword_comparison[
        keyword_comparison["document_count_negative"] > 0
    ]
    .sort_values(
        by=[
            "document_ratio(%)_negative",
            "frequency_negative"
        ],
        ascending=False
    )
)

print("\n비추천 리뷰 주요 키워드 비교")
print(
    negative_feature_keywords.head(20).to_string(index=False)
)

positive_keywords.to_csv(
    "data/results/positive_keywords.csv",
    index=False,
    encoding="utf-8-sig"
)

negative_keywords.to_csv(
    "data/results/negative_keywords.csv",
    index=False,
    encoding="utf-8-sig"
)

keyword_comparison.to_csv(
    "data/results/keyword_comparison.csv",
    index=False,
    encoding="utf-8-sig"
)

print("\n긍정·부정 리뷰 키워드 비교 분석 완료")



Path("data/results").mkdir(parents=True, exist_ok=True)

playtime_labels = [
    "50시간 미만",
    "50~100시간",
    "100~300시간",
    "300시간 이상"
]

df["playtime_group"] = pd.cut(
    df["playtime"] / 60,
    bins=[0, 50, 100, 300, float("inf")],
    labels=playtime_labels,
    right=False,
    include_lowest=True
)

playtime_summary = []

for label in playtime_labels:
    group = df[df["playtime_group"] == label]

    if len(group) == 0:
        continue

    playtime_summary.append({
        "playtime_group": label,
        "review_count": len(group),
        "review_ratio(%)": round(
            len(group) / len(df) * 100, 2
        ),
        "recommend_count": int(group["recommend"].sum()),
        "negative_count": int(
            (group["recommend"] == 0).sum()
        ),
        "recommend_ratio(%)": round(
            group["recommend"].mean() * 100, 2
        ),
        "playtime_mean": round(
            (group["playtime"] / 60).mean(), 2
        ),
        "review_length_mean": round(
            group["review_length"].mean(), 2
        ),
        "review_length_median": round(
            group["review_length"].median(), 2
        ),
        "likes_mean": round(
            group["likes"].mean(), 2
        ),
        "funny_mean": round(
            group["funny"].mean(), 2
        )
    })

playtime_summary_df = pd.DataFrame(playtime_summary)

print("\n플레이 시간 구간별 리뷰 특성 분석")
print(playtime_summary_df.to_string(index=False))


playtime_keyword_results = []

for label in playtime_labels:
    group = df[df["playtime_group"] == label]

    if group.empty:
        continue

    frequency_counter = Counter()
    document_counter = Counter()

    for review in group["review"].fillna(""):
        tokens = tokenize_review(review)

        frequency_counter.update(tokens)
        document_counter.update(set(tokens))

    for keyword, frequency in frequency_counter.most_common():
        document_count = document_counter[keyword]

        playtime_keyword_results.append({
            "playtime_group": label,
            "keyword": keyword,
            "frequency": frequency,
            "document_count": document_count,
            "document_ratio(%)": round(
                document_count / len(group) * 100, 2
            )
        })

playtime_keywords_df = pd.DataFrame(
    playtime_keyword_results,
    columns=[
        "playtime_group",
        "keyword",
        "frequency",
        "document_count",
        "document_ratio(%)"
    ]
)

print("\n플레이 시간 구간별 주요 키워드")

for label in playtime_labels:
    group_keywords = playtime_keywords_df[
        playtime_keywords_df["playtime_group"] == label
    ]

    print(f"\n[{label}]")
    print(
        group_keywords.head(15).to_string(index=False)
    )


representative_reviews = []

for label in playtime_labels:
    group = df[df["playtime_group"] == label]

    top_reviews = (
        group.sort_values(
            by=["likes", "review_length"],
            ascending=[False, False]
        ).head(5)
    )

    representative_reviews.append(
        top_reviews[
            [
                "id",
                "playtime_group",
                "review",
                "recommend",
                "likes",
                "funny",
                "playtime_hours",
                "review_length"
            ]
        ]
    )

playtime_representative_df = pd.concat(
    representative_reviews,
    ignore_index=True
)

print("\n플레이 시간 구간별 대표 리뷰")
print(
    playtime_representative_df.to_string(index=False)
)


playtime_summary_df.to_csv(
    "data/results/playtime_group_summary.csv",
    index=False,
    encoding="utf-8-sig"
)

playtime_keywords_df.to_csv(
    "data/results/playtime_group_keywords.csv",
    index=False,
    encoding="utf-8-sig"
)

playtime_representative_df.to_csv(
    "data/results/playtime_group_representative_reviews.csv",
    index=False,
    encoding="utf-8-sig"
)

print("\n플레이 시간 기반 리뷰 특성 분석 완료")




Path("data/results").mkdir(parents=True, exist_ok=True)

likes_labels = [
    "반응 없는 리뷰",
    "일반 공감 리뷰",
    "높은 공감 리뷰"
]

df["likes_group"] = pd.cut(
    df["likes"],
    bins=[0, 1, 5, float("inf")],
    labels=likes_labels,
    right=False,
    include_lowest=True
)



likes_group_summary = []

for label in likes_labels:
    group = df[df["likes_group"] == label]

    if group.empty:
        continue

    likes_group_summary.append({
        "likes_group": label,
        "review_count": len(group),
        "review_ratio(%)": round(
            len(group) / len(df) * 100, 2
        ),
        "recommend_count": int(
            (group["recommend"] == 1).sum()
        ),
        "negative_count": int(
            (group["recommend"] == 0).sum()
        ),
        "recommend_ratio(%)": round(
            group["recommend"].mean() * 100, 2
        ),
        "likes_mean": round(
            group["likes"].mean(), 2
        ),
        "likes_max": group["likes"].max(),
        "funny_mean": round(
            group["funny"].mean(), 2
        ),
        "playtime_mean": round(
            group["playtime_hours"].mean(), 2
        ),
        "playtime_median": round(
            group["playtime_hours"].median(), 2
        ),
        "review_length_mean": round(
            group["review_length"].mean(), 2
        ),
        "review_length_median": round(
            group["review_length"].median(), 2
        )
    })

likes_group_summary_df = pd.DataFrame(
    likes_group_summary
)



likes_correlation = df[
    [
        "likes",
        "funny",
        "playtime_hours",
        "review_length",
        "recommend"
    ]
].corr(method="pearson")["likes"].round(4)

likes_correlation_df = (
    likes_correlation
    .drop("likes")
    .rename("correlation")
    .reset_index()
    .rename(columns={"index": "variable"})
)




likes_keyword_results = []

for label in likes_labels:
    group = df[df["likes_group"] == label]

    if group.empty:
        continue

    group_keywords = analyze_group_keywords(
        group, label
    )

    group_keywords.insert(
        0, "likes_group", label
    )

    likes_keyword_results.append(group_keywords)

likes_keywords_df = pd.concat(
    likes_keyword_results,
    ignore_index=True
) if likes_keyword_results else pd.DataFrame(
    columns=[
        "likes_group",
        "keyword",
        "frequency",
        "document_count",
        "document_ratio(%)"
    ]
)



liked_reviews = df[df["likes"] >= 1]
unliked_reviews = df[df["likes"] == 0]

liked_keywords = analyze_group_keywords(
    liked_reviews, "공감"
)

unliked_keywords = analyze_group_keywords(
    unliked_reviews, "좋아요 없음"
)

likes_keyword_comparison = pd.merge(
    liked_keywords,
    unliked_keywords,
    on="keyword",
    how="outer",
    suffixes=("_liked", "_unliked")
).fillna(0)

likes_keyword_comparison["ratio_difference"] = (
    likes_keyword_comparison["document_ratio(%)_liked"]
    - likes_keyword_comparison["document_ratio(%)_unliked"]
).round(2)

likes_keyword_comparison = (
    likes_keyword_comparison.sort_values(
        by=[
            "ratio_difference",
            "document_count_liked"
        ],
        ascending=False
    )
)



likes_representative_df = (
    df[df["likes"] >= 1]
    .sort_values(
        by=["likes", "review_length"],
        ascending=[False, False]
    )
    .head(10)
    [
        [
            "id",
            "likes_group",
            "review",
            "recommend",
            "likes",
            "funny",
            "playtime_hours",
            "review_length",
            "created_at"
        ]
    ]
)


likes_group_summary_df.to_csv(
    "data/results/likes_group_summary.csv",
    index=False,
    encoding="utf-8-sig"
)

likes_correlation_df.to_csv(
    "data/results/likes_correlation.csv",
    index=False,
    encoding="utf-8-sig"
)

likes_keywords_df.to_csv(
    "data/results/likes_group_keywords.csv",
    index=False,
    encoding="utf-8-sig"
)

likes_keyword_comparison.to_csv(
    "data/results/likes_keyword_comparison.csv",
    index=False,
    encoding="utf-8-sig"
)

likes_representative_df.to_csv(
    "data/results/likes_representative_reviews.csv",
    index=False,
    encoding="utf-8-sig"
)

print("\n좋아요 수 기반 공감 리뷰 분석 완료")



Path("data/results").mkdir(parents=True, exist_ok=True)


negative_factor_reviews = df[
    df["recommend"] == 0
].copy()



negative_factor_rules = {
    "초기 진입장벽": [
        "튜토리얼", "초보자", "가이드",
        "설명 부족", "어렵"
    ],
    "반복성 및 콘텐츠": [
        "반복", "노동", "질리",
        "목표", "뭘 해야", "할게 없"
    ],
    "사운드 및 기술적 문제": [
        "브금", "배경음악", "끊기",
        "버그", "오류", "렉", "튕김"
    ],
    "게임 시스템 및 편의성": [
        "히트박스", "통발", "조작",
        "불편", "쓰레기 잡힘", "사라짐"
    ],
    "경제 및 밸런스": [
        "돈", "수익", "밸런스",
        "난이도", "안 벌림"
    ],
    "캐릭터 및 상호작용": [
        "npc", "주민", "대화",
        "싸가지"
    ],
    "개인 취향 및 흥미": [
        "취향", "흥미", "맞지",
        "재미없", "지루"
    ]
}



negative_factor_results = []

for _, row in negative_factor_reviews.iterrows():

    review_text = str(row["review"]).lower()
    matched_factors = []

    for factor, keywords in negative_factor_rules.items():

        matched_keywords = [
            keyword for keyword in keywords
            if keyword.lower() in review_text
        ]

        if matched_keywords:

            matched_factors.append(factor)

            negative_factor_results.append({
                "id": row["id"],
                "factor": factor,
                "matched_keywords": ", ".join(
                    matched_keywords
                ),
                "review": row["review"],
                "likes": row["likes"],
                "funny": row["funny"],
                "playtime_hours": row["playtime_hours"],
                "review_length": row["review_length"]
            })


    if not matched_factors:

        negative_factor_results.append({
            "id": row["id"],
            "factor": "기타",
            "matched_keywords": "",
            "review": row["review"],
            "likes": row["likes"],
            "funny": row["funny"],
            "playtime_hours": row["playtime_hours"],
            "review_length": row["review_length"]
        })

negative_factor_df = pd.DataFrame(
    negative_factor_results,
    columns=[
        "id",
        "factor",
        "matched_keywords",
        "review",
        "likes",
        "funny",
        "playtime_hours",
        "review_length"
    ]
)



negative_factor_summary = []

negative_total = len(negative_factor_reviews)

for factor in list(negative_factor_rules.keys()) + ["기타"]:

    group = negative_factor_df[
        negative_factor_df["factor"] == factor
    ]

    review_count = group["id"].nunique()

    negative_factor_summary.append({
        "factor": factor,
        "review_count": review_count,
        "document_ratio(%)": round(
            review_count / negative_total * 100, 2
        ) if negative_total else 0,
        "likes_sum": int(group["likes"].sum()),
        "likes_mean": round(
            group["likes"].mean(), 2
        ) if review_count else 0,
        "playtime_mean": round(
            group["playtime_hours"].mean(), 2
        ) if review_count else 0,
        "review_length_mean": round(
            group["review_length"].mean(), 2
        ) if review_count else 0
    })

negative_factor_summary_df = pd.DataFrame(
    negative_factor_summary
).sort_values(
    by=["review_count", "likes_sum"],
    ascending=[False, False]
)



improvement_rules = {
    "초기 진입장벽":
        "초보자 튜토리얼 및 게임 진행 안내 강화",

    "반복성 및 콘텐츠":
        "반복 플레이 완화 및 콘텐츠 다양성 확대",

    "사운드 및 기술적 문제":
        "사운드 재생 안정성 및 기술적 오류 점검",

    "게임 시스템 및 편의성":
        "게임 조작 및 시스템 편의성 개선",

    "경제 및 밸런스":
        "게임 내 경제 구조 및 난이도 적정성 검토",

    "캐릭터 및 상호작용":
        "NPC 반응 및 캐릭터 상호작용 개선",

    "개인 취향 및 흥미":
        "게임 특성 및 콘텐츠 정보 제공 강화",

    "기타":
        "리뷰 원문 확인 및 추가 원인 분석"
}



negative_improvement_df = (
    negative_factor_summary_df[
        negative_factor_summary_df["review_count"] > 0
    ].copy()
)

negative_improvement_df["improvement"] = (
    negative_improvement_df["factor"]
    .map(improvement_rules)
)



negative_factor_representative_df = (
    negative_factor_df
    .sort_values(
        by=["likes", "review_length"],
        ascending=[False, False]
    )
    .groupby("factor", sort=False)
    .head(3)
    .reset_index(drop=True)
)


negative_factor_df.to_csv(
    "data/results/negative_review_factors.csv",
    index=False,
    encoding="utf-8-sig"
)

negative_factor_summary_df.to_csv(
    "data/results/negative_factor_summary.csv",
    index=False,
    encoding="utf-8-sig"
)

negative_improvement_df.to_csv(
    "data/results/negative_improvement.csv",
    index=False,
    encoding="utf-8-sig"
)

negative_factor_representative_df.to_csv(
    "data/results/negative_factor_representative_reviews.csv",
    index=False,
    encoding="utf-8-sig"
)

print("\n부정 리뷰 핵심 요인 분석 완료")
