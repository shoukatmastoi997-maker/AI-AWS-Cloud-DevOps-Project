import ReactMarkdown from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import bash from "highlight.js/lib/languages/bash";
import javascript from "highlight.js/lib/languages/javascript";
import json from "highlight.js/lib/languages/json";
import python from "highlight.js/lib/languages/python";

const plugins = [[rehypeHighlight, { languages: { bash, javascript, json, python } }]];

export default function MarkdownContent({ content }) {
  return <ReactMarkdown rehypePlugins={plugins}>{content}</ReactMarkdown>;
}
