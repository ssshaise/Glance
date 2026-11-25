import { safeStorage } from 'electron';
import fs from 'node:fs/promises';
import path from 'node:path';
import appData from 'appdata-path';
import log from 'electron-log';
import type { SecretKeyName } from '../preload/types';

const secretsPath = path.join(appData('Glance'), 'Glance', 'secrets.bin');

export async function setSecret(key: SecretKeyName, value: string): Promise<boolean> {
  try {
    const existing = await readAllSecrets();
    existing[key] = value;
    
    if (safeStorage.isEncryptionAvailable()) {
      const buffer = safeStorage.encryptString(JSON.stringify(existing));
      await fs.mkdir(path.dirname(secretsPath), { recursive: true });
      await fs.writeFile(secretsPath, buffer);
      return true;
    } else {
      // Fallback for non-encrypted dev environments
      await fs.mkdir(path.dirname(secretsPath), { recursive: true });
      await fs.writeFile(secretsPath, JSON.stringify(existing), 'utf-8');
      return true;
    }
  } catch (err) {
    log.error('[Secrets] Failed to set secret:', err);
    return false;
  }
}

export async function hasSecret(key: SecretKeyName): Promise<boolean> {
  const secrets = await readAllSecrets();
  return Boolean(secrets[key]);
}

export async function deleteSecret(key: SecretKeyName): Promise<boolean> {
  try {
    const existing = await readAllSecrets();
    delete existing[key];
    if (safeStorage.isEncryptionAvailable()) {
      const buffer = safeStorage.encryptString(JSON.stringify(existing));
      await fs.writeFile(secretsPath, buffer);
    } else {
      await fs.writeFile(secretsPath, JSON.stringify(existing), 'utf-8');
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
    const res = await fetch(`http://127.0.0.1:${port}/api/internal/secrets`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify(secrets)
    });
    return res.status === 200;
  } catch (err) {
    log.error('[Secrets] Failed to sync secrets to backend:', err);
    return false;
  }
}
