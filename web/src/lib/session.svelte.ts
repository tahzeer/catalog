import { api } from "./api";

export type User = { id: string; email: string; name: string | null };

class Session {
	user = $state<User | null>(null);
	setupRequired = $state(false);
	loaded = $state(false);
	error = $state("");

	async refresh() {
		try {
			const state = await api<{ setup_required: boolean; user: User | null }>(
				"/v1/auth/state"
			);
			this.setupRequired = state.setup_required;
			this.user = state.user;
		} catch {
			this.user = null;
		} finally {
			this.loaded = true;
		}
	}

	async login(email: string, password: string) {
		this.error = "";
		try {
			this.user = await api<User>("/v1/auth/login", {
				method: "POST",
				body: JSON.stringify({ email, password })
			});
			this.setupRequired = false;
			return true;
		} catch (cause) {
			this.error = cause instanceof Error ? "Email or password is wrong." : "Sign in failed.";
			return false;
		}
	}

	async setup(email: string, password: string, name: string) {
		this.error = "";
		try {
			this.user = await api<User>("/v1/auth/setup", {
				method: "POST",
				body: JSON.stringify({ email, password, name })
			});
			this.setupRequired = false;
			return true;
		} catch (cause) {
			this.error = cause instanceof Error ? cause.message : "Could not create the account.";
			return false;
		}
	}

	async logout() {
		await api("/v1/auth/logout", { method: "POST" });
		this.user = null;
	}
}

export const session = new Session();
