import { useId, useMemo } from "react";
import { Fragment, jsx, jsxs } from "react/jsx-runtime";
import { toJsxRuntime } from "hast-util-to-jsx-runtime";
import remarkGfm from "remark-gfm";
import remarkParse from "remark-parse";
import remarkRehype from "remark-rehype";
import { unified } from "unified";

const markdown = unified().use(remarkParse).use(remarkGfm);

export function ResponseMarkdown({ content }: { content: string }) {
    const id = useId();
    const prefix = `response-${id.replaceAll(":", "")}-`;
    const footnoteLabel = `${prefix}footnote-label`;

    const response = useMemo(() => {
        // Raw HTML stays disabled. Generated Markdown links and images also need explicit handling.
        const processor = markdown().use(remarkRehype, { clobberPrefix: prefix });
        const tree = processor.runSync(processor.parse(content));

        return toJsxRuntime(tree, {
            Fragment,
            jsx,
            jsxs,
            components: {
                a: ({ href, children, "aria-describedby": description, ...props }) => {
                    const allowed = href?.startsWith(`#${prefix}`) || /^(https?:\/\/|mailto:)/i.test(href ?? "");
                    return allowed ? (
                        <a {...props} href={href} aria-describedby={description === "footnote-label" ? footnoteLabel : description}>
                            {children}
                        </a>
                    ) : <>{children}</>;
                },
                h2: ({ id, ...props }) => <h2 {...props} id={id === "footnote-label" ? footnoteLabel : id} />,
                img: ({ alt }) => <>{alt}</>,
                pre: (props) => <pre {...props} tabIndex={0} />,
                table: (props) => (
                    <div className="response-table" role="region" aria-label="Response table" tabIndex={0}>
                        <table {...props} />
                    </div>
                ),
                th: (props) => <th {...props} scope="col" />,
            },
        });
    }, [content, footnoteLabel, prefix]);

    return <div className="response-markdown">{response}</div>;
}
