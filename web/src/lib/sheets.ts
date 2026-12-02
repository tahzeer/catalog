import { api, type FilesResponse, type PreviewResponse } from "./api";

export type Sheet = {
	svg: string;
	pages: number;
	pageSize: string | null;
	ratio: number;
	durationMs: number;
};

/** The page shape comes from the compiled SVG, so a receipt and a certificate
 *  are not forced into one aspect ratio. */
function pageRatio(svg: string): number {
	const viewBox = svg.match(/viewBox="([\d.\-\s]+)"/);
	if (viewBox) {
		const [, , width, height] = viewBox[1].trim().split(/\s+/).map(Number);
		if (width > 0 && height > 0) return width / height;
	}
	return 210 / 297;
}

const cache = new Map<string, Promise<Sheet | null>>();

let running = 0;
const waiting: (() => void)[] = [];

async function throughQueue<T>(task: () => Promise<T>): Promise<T> {
	if (running >= 3) await new Promise<void>((resolve) => waiting.push(resolve));
	running += 1;
	try {
		return await task();
	} finally {
		running -= 1;
		waiting.shift()?.();
	}
}

async function fetchSheet(
	namespace: string,
	slug: string,
	version: string
): Promise<Sheet | null> {
	const files = await api<FilesResponse>(
		`/v1/templates/${namespace}/${slug}/versions/${version}/files`
	);
	const sample = JSON.parse(files.files["sample.json"] ?? "{}");
	const manifest = JSON.parse(files.files["catalog.json"] ?? "{}");
	const preview = await api<PreviewResponse>("/v1/preview", {
		method: "POST",
		body: JSON.stringify({ template: `${namespace}/${slug}`, version, data: sample })
	});
	const size = manifest?.page?.size;
	return {
		svg: preview.svg,
		pages: preview.page_count,
		pageSize: typeof size === "string" ? size : null,
		ratio: pageRatio(preview.svg),
		durationMs: preview.duration_ms
	};
}

/**
 * The gallery shows every template's own sample, which means one compile per
 * card. Results are cached for the session and the queue keeps a cold page
 * from firing a compile for every card at once.
 */
export function loadSheet(namespace: string, slug: string, version: string): Promise<Sheet | null> {
	if (!version) return Promise.resolve(null);
	const key = `${namespace}/${slug}@${version}`;
	const hit = cache.get(key);
	if (hit) return hit;
	const task = throughQueue(() => fetchSheet(namespace, slug, version)).catch(() => null);
	cache.set(key, task);
	return task;
}

export function measure(sheet: Sheet): string {
	const pages = `${sheet.pages} page${sheet.pages === 1 ? "" : "s"}`;
	return sheet.pageSize ? `${pages} · ${sheet.pageSize}` : pages;
}
