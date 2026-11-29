import { Fragment, type ReactNode } from "react";

function renderInlineSegments(text: string): ReactNode[] {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return tokens.map((token, idx) => {
    if (token.startsWith("**") && token.endsWith("**") && token.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-slate-900">
          {token.slice(2, -2)}
        </strong>
      );
    }
    if (token.startsWith("`") && token.endsWith("`") && token.length > 2) {
      return (
        <code
          key={idx}
          className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs text-slate-800"
        >
          {token.slice(1, -1)}
        </code>
      );
    }
    return <Fragment key={idx}>{token}</Fragment>;
  });
}

export function MarkdownNarrative({ content }: { content: string }): JSX.Element {
  const lines = content.split(/\r?\n/);
  const blocks: ReactNode[] = [];
  let listItems: string[] = [];

  const flushList = (keyPrefix: string) => {
    if (listItems.length === 0) return;
    blocks.push(
      <ul key={`${keyPrefix}-list`} className="list-disc pl-5 space-y-1.5 text-sm text-slate-700">
        {listItems.map((item, idx) => (
          <li key={idx} className="leading-relaxed">
            {renderInlineSegments(item)}
          </li>
        ))}
      </ul>
    );
    listItems = [];
  };

  lines.forEach((rawLine, index) => {
    const trimmed = rawLine.trim();
    if (!trimmed) {
      flushList(`empty-${index}`);
      return;
    }

    if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
      listItems.push(trimmed.slice(2).trim());
      return;
    }

    flushList(`line-${index}`);

    if (trimmed.startsWith("### ")) {
      blocks.push(
        <h4 key={index} className="text-sm font-semibold text-slate-900 pt-2">
          {renderInlineSegments(trimmed.slice(4))}
        </h4>
      );
    } else if (trimmed.startsWith("## ")) {
      blocks.push(
        <h3 key={index} className="text-base font-semibold text-slate-900 pt-2">
          {renderInlineSegments(trimmed.slice(3))}
        </h3>
      );
    } else if (trimmed.startsWith("# ")) {
      blocks.push(
        <h2 key={index} className="text-lg font-semibold text-slate-900 pt-2">
          {renderInlineSegments(trimmed.slice(2))}
        </h2>
      );
    } else if (
      trimmed.startsWith("*") &&
      trimmed.endsWith("*") &&
      trimmed.length > 2 &&
      !trimmed.startsWith("**")
    ) {
      blocks.push(
        <p key={index} className="text-xs italic text-slate-500 leading-relaxed">
          {trimmed.slice(1, -1)}
        </p>
      );
    } else {
      blocks.push(
        <p key={index} className="text-sm text-slate-700 leading-relaxed">
          {renderInlineSegments(trimmed)}
        </p>
      );
    }
  });

  flushList("end");

  return <div className="space-y-2.5">{blocks}</div>;
}
