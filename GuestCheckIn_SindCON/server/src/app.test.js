import assert from 'node:assert/strict';
import test, { after } from 'node:test';
import request from 'supertest';

import { createApp } from './app.js';
import { resetDb } from './db.js';

const app = createApp();
const photo = 'data:image/jpeg;base64,' + Buffer.from('fake-image').toString('base64');

after(async () => {
  await resetDb();
});

test('registers a guest', async () => {
  await resetDb();

  const response = await request(app).post('/api/guests').send({
    name: 'Maria Silva',
    email: 'maria@example.com',
    cpf: '123.456.789-00',
    photo,
  });

  assert.equal(response.status, 201);
  assert.equal(response.body.guest.name, 'Maria Silva');
});

test('protects guests list', async () => {
  const response = await request(app).get('/api/guests');

  assert.equal(response.status, 401);
});

test('authenticates and lists guests', async () => {
  const login = await request(app).post('/api/auth/login').send({ password: 'admin123' });
  const response = await request(app)
    .get('/api/guests')
    .set('Authorization', `Bearer ${login.body.token}`);

  assert.equal(response.status, 200);
  assert.ok(Array.isArray(response.body.guests));
});

test('reports local database status', async () => {
  const response = await request(app).get('/api/status');

  assert.equal(response.status, 200);
  assert.equal(response.body.ok, true);
  assert.equal(response.body.database.type, 'local-json');
  assert.equal(typeof response.body.database.guestCount, 'number');
});

test('resets all local data with authentication', async () => {
  await request(app).post('/api/guests').send({
    name: 'Joao Silva',
    email: 'joao@example.com',
    cpf: '222.333.444-55',
    photo,
  });
  const login = await request(app).post('/api/auth/login').send({ password: 'admin123' });

  const reset = await request(app)
    .post('/api/admin/reset')
    .set('Authorization', `Bearer ${login.body.token}`);
  const list = await request(app)
    .get('/api/guests')
    .set('Authorization', `Bearer ${login.body.token}`);

  assert.equal(reset.status, 200);
  assert.equal(reset.body.ok, true);
  assert.deepEqual(list.body.guests, []);
});
