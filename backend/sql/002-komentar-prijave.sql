-- =====================================================================
-- Migracija 002: komentarji pri prijavi (US-09)
--
-- Za OBSTOJEČE baze, ustvarjene s 001-schema.sql pred dodajanjem komentarjev
-- (lokalna baza solski_ikt in produkcijska baza na Railwayu). Nove namestitve
-- in testi tabelo dobijo že iz 001-schema.sql, zato je ta skripta tam odveč.
-- Skripta je idempotentna: večkratni zagon ne spremeni ničesar.
--
-- Zagon (lokalno, kot root ali uporabnik z DDL pravicami):
--   mysql -u root -p solski_ikt < backend/sql/002-komentar-prijave.sql
-- Railway: `railway connect` na storitvi MySQL, nato vsebino skripte izvedi v odjemalcu.
-- =====================================================================

CREATE TABLE IF NOT EXISTS komentar_prijave (
    id            INT           NOT NULL AUTO_INCREMENT,
    prijava_id    INT           NOT NULL,
    avtor_id      INT           NOT NULL,
    besedilo      VARCHAR(2000) NOT NULL,
    ustvarjen_ob  DATETIME      NOT NULL DEFAULT (UTC_TIMESTAMP()),

    CONSTRAINT pk_komentar_prijave PRIMARY KEY (id),
    CONSTRAINT fk_komentar_prijava FOREIGN KEY (prijava_id) REFERENCES prijava_tezave (id),
    CONSTRAINT fk_komentar_avtor FOREIGN KEY (avtor_id) REFERENCES uporabnik (id),
    CONSTRAINT chk_komentar_besedilo CHECK (TRIM(besedilo) <> ''),

    INDEX ix_komentar_prijava_ustvarjen (prijava_id, ustvarjen_ob, id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci;
