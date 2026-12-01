const KEY = "catalog.key";

export class ApiError extends Error {
	status: number;
	body: unknown;

	constructor(status: number, body: unknown) {
		super(`request failed with ${status}`);
		this.status = status;
		this.body = body;
	}

	get problems(): { pointer: string; message: string }[] {
		const detail = this.body as { errors?: { pointer?: string; message?: string }[] } | null;
		return (detail?.errors ?? []).map((item) => ({
			pointer: item.pointer ?? "/",
			message: item.message ?? "invalid"
		}));
	}
}

export function getKey(): string {
	if (typeof localStorage === "undefined") return "";
	return localStorage.getItem(KEY) ?? "";
}

export function setKey(value: string): void {
	localStorage.setItem(KEY, value.trim());
}

export function clearKey(): void {
	localStorage.removeItem(KEY);
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
	const headers = new Headers(init.headers);
	const key = getKey();
	if (key) headers.set("authorization", `Bearer ${key}`);
	if (init.body && !headers.has("content-type")) headers.set("content-type", "application/json");

	const response = await fetch(path, { ...init, headers });
	const text = await response.text();
	const body = text ? JSON.parse(text) : null;
	if (!response.ok) throw new ApiError(response.status, body);
	return body as T;
}

export type TemplateSummary = {
	namespace: string;
	slug: string;
	title: string;
	description: string;
	tags: string[];
	license: string;
	latest: string | null;
	stable: string | null;
	updated_at: string;
};

export type VersionRow = {
	version: string;
	status: string;
	published_at: string | null;
	engine: string;
	content_hash: string;
};

export type TemplateDetail = {
	namespace: string;
	slug: string;
	title: string;
	description: string;
	tags: string[];
	license: string;
	updated_at: string;
	channels: Record<string, string | null>;
	versions: VersionRow[];
};

export type RenderSummary = {
	id: string;
	status: string;
	format: string;
	cache_hit: boolean;
	page_count: number | null;
	created_at: string;
};

export type Meta = {
	version: string;
	engines: string[];
	image_digest: string;
	storage: string;
	queue: string;
	limits: Record<string, number>;
};

export type FilesResponse = { files: Record<string, string>; entry: string };

export type PreviewResponse = { svg: string; page_count: number; duration_ms: number };

export type PublishResponse = {
	version: string;
	content_hash: string;
	status: string;
	checks: { name: string; ok: boolean }[];
};
