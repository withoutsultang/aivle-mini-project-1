"""2026-10-28 정리 시 추가한 제한 재현 도구. 과거 팀 코드와 별개."""
import argparse
import csv
import math
import json
from datetime import date
from pathlib import Path


def inspect_training_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.reader(source, strict=True)
        header = next(rows, [])
        if not {"subject", "Activity"}.issubset(header):
            raise ValueError("필수 열 subject, Activity가 필요합니다.")
        if len(set(header)) != len(header) or any(not name.strip() for name in header):
            raise ValueError("중복되거나 빈 열 이름이 있습니다.")
        sensor_columns = [i for i, name in enumerate(header) if name not in ("subject", "Activity")]
        if not sensor_columns:
            raise ValueError("센서 특성 열이 하나 이상 필요합니다.")
        count = 0
        for row in rows:
            if len(row) != len(header):
                raise ValueError(f"{rows.line_num}행: 헤더와 열 개수가 다릅니다.")
            for name, value in zip(header, row):
                if not value.strip():
                    raise ValueError(f"{rows.line_num}행 {name}: 결측값입니다.")
            for i in sensor_columns:
                try:
                    valid = math.isfinite(float(row[i]))
                except ValueError:
                    valid = False
                if not valid:
                    raise ValueError(f"{rows.line_num}행 {header[i]}: 유한한 숫자가 필요합니다.")
            count += 1
        if not count:
            raise ValueError("데이터 행이 없습니다.")
    return count, len(sensor_columns)


def main():
    parser = argparse.ArgumentParser(description="HAR EDA RF baseline verification")
    parser.add_argument("--data-dir", type=Path, default=Path("data/har"))
    parser.add_argument("--output", type=Path, default=Path("results/har_eda_current.json"))
    parser.add_argument("--check-input", action="store_true", help="Validate the training CSV without fitting or writing results")
    args = parser.parse_args()
    if args.check_input:
        try:
            count, sensors = inspect_training_csv(args.data_dir / "data01_train.csv")
        except (OSError, ValueError, csv.Error) as error:
            parser.exit(1, f"입력 오류: {error}\n")
        print(f"입력 확인: {count}행, 센서 특성 {sensors}개")
        return

    import pandas as pd
    import sklearn
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import LabelEncoder
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import confusion_matrix, accuracy_score
    frame = pd.read_csv(args.data_dir / "data01_train.csv").drop(columns="subject")
    features = frame.drop(columns="Activity")
    labels = LabelEncoder().fit_transform(frame["Activity"])
    x_train, x_valid, y_train, y_valid = train_test_split(features, labels, test_size=0.2, random_state=42)
    model = RandomForestClassifier(random_state=42)
    model.fit(x_train, y_train)
    predictions = model.predict(x_valid)
    result = {
        "run_date": date.today().isoformat(), "sklearn_version": sklearn.__version__,
        "training_rows": len(x_train), "validation_rows": len(x_valid),
        "accuracy": accuracy_score(y_valid, predictions),
        "confusion_matrix": confusion_matrix(y_valid, predictions).tolist(),
        "important_top5": [features.columns[i] for i in model.feature_importances_.argsort()[::-1][:5]],
        "scope": "Current EDA RF validation only; not historical hierarchical DNN reproduction",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
