import { safeStorage } from 'electron';
import fs from 'node:fs/promises';
import path from 'node:path';
import appData from 'appdata-path';
import log from 'electron-log';
import type { SecretKeyName } from '../preload/types';

const secretsPath = path.join(appData('Glance'), 'Glance', 'secrets.bin');

const USER_SCOPED_KEYS: SecretKeyName[] = [
  'OPENAI_API_KEY',
  'ANTHROPIC_API_KEY',
  'GEMINI_API_KEY',
  'GROQ_API_KEY',
  'TAVILY_API_KEY'
];

const GLOBAL_KEYS: SecretKeyName[] = [
  'SUPABASE_URL',
  'SUPABASE_ANON_KEY',
  'SUPABASE_ACCESS_TOKEN',
  'SUPABASE_REFRESH_TOKEN',
  'SUPABASE_USER_JSON'
];

function getActiveUserId(secrets: Record<string, string>): string {
  const rawUser = secrets['SUPABASE_USER_JSON'];
  if (!rawUser) return '';
  try {
    const parsed = JSON.parse(rawUser);
    return parsed?.id ? String(parsed.id) : '';
  } catch {
    return '';
  }
}

function resolveStorageKey(secrets: Record<string, string>, key: SecretKeyName): string | null {
  if (!USER_SCOPED_KEYS.includes(key)) {
    return key;
  }
  const userId = getActiveUserId(secrets);
  if (!userId) {
    return null;
  }
  return `user:${userId}:${key}`;
}

async function writeAllSecrets(secrets: Record<string, string>): Promise<void> {
  if (safeStorage.isEncryptionAvailable()) {
    const buffer = safeStorage.encryptString(JSON.stringify(secrets));
    await fs.mkdir(path.dirname(secretsPath), { recursive: true });
    await fs.writeFile(secretsPath, buffer);
  } else {
    // Fallback for non-encrypted dev environments
    await fs.mkdir(path.dirname(secretsPath), { recursive: true });
    await fs.writeFile(secretsPath, JSON.stringify(secrets), 'utf-8');
  }
}

export async function setSecret(key: SecretKeyName, value: string): Promise<boolean> {
  try {
    const existing = await readAllSecrets();
    const storageKey = resolveStorageKey(existing, key);
    if (!storageKey) {
      log.warn(`[Secrets] Refused to store user-scoped key ${key} while signed out.`);
      return false;
    }
    existing[storageKey] = value;
    await writeAllSecrets(existing);
    return true;
  } catch (err) {
    log.error('[Secrets] Failed to set secret:', err);
    return false;
  }
}

export async function hasSecret(key: SecretKeyName): Promise<boolean> {
  const secrets = await readAllSecrets();
  const storageKey = resolveStorageKey(secrets, key);
  if (!storageKey) return false;
  return Boolean(secrets[storageKey]);
}

export async function deleteSecret(key: SecretKeyName): Promise<boolean> {
  try {
    const existing = await readAllSecrets();
    const storageKey = resolveStorageKey(existing, key);
    if (storageKey) {
      delete existing[storageKey];
      await writeAllSecrets(existing);
    }
    return true;
  } catch (err) {
    log.error('[Secrets] Failed to delete secret:', err);
    return false;
  }
}

export async function readAllSecrets(): Promise<Record<string, string>> {
  try {
    const buffer = await fs.readFile(secretsPath);
    if (safeStorage.isEncryptionAvailable()) {
      const decrypted = safeStorage.decryptString(buffer);
      return JSON.parse(decrypted);
    } else {
      return JSON.parse(buffer.toString('utf-8'));
    }
  } catch {
    return {};
  }
}

export async function syncSecretsToBackend(port: number, token: string): Promise<boolean> {
  try {
    const secrets = await readAllSecrets();
    const userId = getActiveUserId(secrets);
    const payload: Record<string, string> = {};

    for (const k of GLOBAL_KEYS) {
      if (secrets[k]) {
        payload[k] = secrets[k];
      }
    }
    for (const k of USER_SCOPED_KEYS) {
      payload[k] = userId ? (secrets[`user:${userId}:${k}`] || '') : '';
    }

    const res = await fetch(`http://127.0.0.1:${port}/api/internal/secrets`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify(payload)
    });
    return res.status === 200;
  } catch (err) {
    log.error('[Secrets] Failed to sync secrets to backend:', err);
    return false;
  }
}
