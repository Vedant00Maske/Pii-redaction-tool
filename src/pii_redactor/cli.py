import json
from .config import parse_args, RedactionConfig
from .pipeline import RedactionPipeline
from .evaluate import evaluate, save_report

def main(argv=None):
    args = parse_args(argv)
    config = RedactionConfig(confidence_threshold=args.threshold)
    pipe = RedactionPipeline(config, args.model, args.debug)
    decisions = pipe.redact(args.input, args.output)

    report = {"redactions": len(decisions), "decisions": decisions}
    if args.evaluate:
        with open(args.evaluate, "r", encoding="utf-8") as f:
            gold = json.load(f)
        predictions = {}
        for d in decisions:
            predictions.setdefault(d["record_id"], []).append({
                "start": d["start"], "end": d["end"], "type": d["type"]
            })
        report["evaluation"] = evaluate(predictions, gold)

    save_report(report, args.report)
    print(f"Redacted DOCX: {args.output}")
    print(f"Redaction decisions: {len(decisions)}")
    print(f"Report: {args.report}")

if __name__ == "__main__":
    main()
