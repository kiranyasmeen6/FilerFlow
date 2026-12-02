-- FilerFlow database schema (reference copy, generated with pg_dump).
-- You do NOT need to run this: the backend creates these tables automatically on first start.

--
-- PostgreSQL database dump
--

\restrict HzjLovPx4dk9ua0ySnuchjsq8uMkAMP6FdNWS7JduvpE5mmp5eNoKneWsHaF1kr

-- Dumped from database version 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1)
-- Dumped by pg_dump version 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: account_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.account_status AS ENUM (
    'ACTIVE',
    'SUSPENDED'
);


--
-- Name: integrity_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.integrity_status AS ENUM (
    'MATCH',
    'MISMATCH',
    'ERROR'
);


--
-- Name: ledger_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.ledger_status AS ENUM (
    'PENDING',
    'RECORDED',
    'FAILED'
);


--
-- Name: processing_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.processing_status AS ENUM (
    'UPLOADED',
    'PROCESSING',
    'AWAITING_REVIEW',
    'REVIEWED',
    'FAILED'
);


--
-- Name: record_verification; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.record_verification AS ENUM (
    'UNVERIFIED',
    'VERIFIED',
    'REJECTED'
);


--
-- Name: user_role; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.user_role AS ENUM (
    'TAXPAYER',
    'CONSULTANT',
    'ADMIN'
);


--
-- Name: verification_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.verification_status AS ENUM (
    'PENDING',
    'VERIFIED',
    'REJECTED'
);


--
-- Name: workspace_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.workspace_status AS ENUM (
    'OPEN',
    'ARCHIVED'
);


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: audit_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.audit_events (
    audit_event_id uuid NOT NULL,
    actor_user_id uuid,
    event_type character varying(80) NOT NULL,
    entity_type character varying(60) NOT NULL,
    entity_id uuid NOT NULL,
    event_description text NOT NULL,
    occurred_at timestamp with time zone NOT NULL
);


--
-- Name: consultant_profiles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.consultant_profiles (
    consultant_id uuid NOT NULL,
    user_id uuid NOT NULL,
    professional_information text,
    verification_status public.verification_status NOT NULL,
    verification_date timestamp with time zone,
    verified_by uuid,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: document_ledger_entries; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_ledger_entries (
    ledger_entry_id uuid NOT NULL,
    document_id uuid NOT NULL,
    document_hash character varying(64) NOT NULL,
    hash_algorithm character varying(20) NOT NULL,
    blockchain_network character varying(50) NOT NULL,
    smart_contract_reference character varying(100),
    transaction_hash character varying(100),
    block_reference character varying(100),
    recorded_at timestamp with time zone,
    ledger_status public.ledger_status NOT NULL
);


--
-- Name: extracted_financial_records; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.extracted_financial_records (
    record_id uuid NOT NULL,
    document_id uuid NOT NULL,
    workspace_id uuid NOT NULL,
    record_date date,
    description text,
    amount numeric(18,2) NOT NULL,
    currency character varying(3) NOT NULL,
    extracted_data jsonb,
    extraction_confidence numeric(5,4),
    verification_status public.record_verification NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: financial_documents; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.financial_documents (
    document_id uuid NOT NULL,
    workspace_id uuid NOT NULL,
    uploaded_by uuid NOT NULL,
    document_name character varying(255) NOT NULL,
    document_type character varying(50) NOT NULL,
    storage_path text NOT NULL,
    mime_type character varying(100) NOT NULL,
    file_size bigint NOT NULL,
    original_file_hash character varying(64) NOT NULL,
    processing_status public.processing_status NOT NULL,
    extraction_summary jsonb,
    uploaded_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: integrity_checks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.integrity_checks (
    integrity_check_id uuid NOT NULL,
    document_id uuid NOT NULL,
    ledger_entry_id uuid,
    calculated_hash character varying(64),
    verification_status public.integrity_status NOT NULL,
    checked_at timestamp with time zone NOT NULL,
    failure_reason text
);


--
-- Name: tax_year_workspaces; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.tax_year_workspaces (
    workspace_id uuid NOT NULL,
    taxpayer_id uuid NOT NULL,
    tax_year smallint NOT NULL,
    workspace_status public.workspace_status NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: taxpayer_profiles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.taxpayer_profiles (
    taxpayer_id uuid NOT NULL,
    user_id uuid NOT NULL,
    taxpayer_category character varying(50),
    taxpayer_identification_number text,
    contact_information text,
    address text,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    user_id uuid NOT NULL,
    auth_provider_id uuid NOT NULL,
    email character varying(255) NOT NULL,
    username character varying(50) NOT NULL,
    full_name character varying(150) NOT NULL,
    password_hash character varying(100) NOT NULL,
    role public.user_role NOT NULL,
    account_status public.account_status NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: audit_events audit_events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_events
    ADD CONSTRAINT audit_events_pkey PRIMARY KEY (audit_event_id);


--
-- Name: consultant_profiles consultant_profiles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.consultant_profiles
    ADD CONSTRAINT consultant_profiles_pkey PRIMARY KEY (consultant_id);


--
-- Name: consultant_profiles consultant_profiles_user_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.consultant_profiles
    ADD CONSTRAINT consultant_profiles_user_id_key UNIQUE (user_id);


--
-- Name: document_ledger_entries document_ledger_entries_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_ledger_entries
    ADD CONSTRAINT document_ledger_entries_pkey PRIMARY KEY (ledger_entry_id);


--
-- Name: extracted_financial_records extracted_financial_records_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.extracted_financial_records
    ADD CONSTRAINT extracted_financial_records_pkey PRIMARY KEY (record_id);


--
-- Name: financial_documents financial_documents_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.financial_documents
    ADD CONSTRAINT financial_documents_pkey PRIMARY KEY (document_id);


--
-- Name: integrity_checks integrity_checks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.integrity_checks
    ADD CONSTRAINT integrity_checks_pkey PRIMARY KEY (integrity_check_id);


--
-- Name: tax_year_workspaces tax_year_workspaces_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tax_year_workspaces
    ADD CONSTRAINT tax_year_workspaces_pkey PRIMARY KEY (workspace_id);


--
-- Name: taxpayer_profiles taxpayer_profiles_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.taxpayer_profiles
    ADD CONSTRAINT taxpayer_profiles_pkey PRIMARY KEY (taxpayer_id);


--
-- Name: taxpayer_profiles taxpayer_profiles_user_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.taxpayer_profiles
    ADD CONSTRAINT taxpayer_profiles_user_id_key UNIQUE (user_id);


--
-- Name: tax_year_workspaces uq_workspace_taxpayer_year; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tax_year_workspaces
    ADD CONSTRAINT uq_workspace_taxpayer_year UNIQUE (taxpayer_id, tax_year);


--
-- Name: users users_auth_provider_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_auth_provider_id_key UNIQUE (auth_provider_id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (user_id);


--
-- Name: ix_users_email; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_users_email ON public.users USING btree (email);


--
-- Name: ix_users_username; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_users_username ON public.users USING btree (username);


--
-- Name: audit_events audit_events_actor_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_events
    ADD CONSTRAINT audit_events_actor_user_id_fkey FOREIGN KEY (actor_user_id) REFERENCES public.users(user_id) ON DELETE SET NULL;


--
-- Name: consultant_profiles consultant_profiles_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.consultant_profiles
    ADD CONSTRAINT consultant_profiles_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id) ON DELETE CASCADE;


--
-- Name: consultant_profiles consultant_profiles_verified_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.consultant_profiles
    ADD CONSTRAINT consultant_profiles_verified_by_fkey FOREIGN KEY (verified_by) REFERENCES public.users(user_id);


--
-- Name: document_ledger_entries document_ledger_entries_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_ledger_entries
    ADD CONSTRAINT document_ledger_entries_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.financial_documents(document_id) ON DELETE CASCADE;


--
-- Name: extracted_financial_records extracted_financial_records_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.extracted_financial_records
    ADD CONSTRAINT extracted_financial_records_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.financial_documents(document_id) ON DELETE CASCADE;


--
-- Name: extracted_financial_records extracted_financial_records_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.extracted_financial_records
    ADD CONSTRAINT extracted_financial_records_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.tax_year_workspaces(workspace_id) ON DELETE CASCADE;


--
-- Name: financial_documents financial_documents_uploaded_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.financial_documents
    ADD CONSTRAINT financial_documents_uploaded_by_fkey FOREIGN KEY (uploaded_by) REFERENCES public.users(user_id);


--
-- Name: financial_documents financial_documents_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.financial_documents
    ADD CONSTRAINT financial_documents_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.tax_year_workspaces(workspace_id) ON DELETE CASCADE;


--
-- Name: integrity_checks integrity_checks_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.integrity_checks
    ADD CONSTRAINT integrity_checks_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.financial_documents(document_id) ON DELETE CASCADE;


--
-- Name: integrity_checks integrity_checks_ledger_entry_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.integrity_checks
    ADD CONSTRAINT integrity_checks_ledger_entry_id_fkey FOREIGN KEY (ledger_entry_id) REFERENCES public.document_ledger_entries(ledger_entry_id) ON DELETE SET NULL;


--
-- Name: tax_year_workspaces tax_year_workspaces_taxpayer_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tax_year_workspaces
    ADD CONSTRAINT tax_year_workspaces_taxpayer_id_fkey FOREIGN KEY (taxpayer_id) REFERENCES public.taxpayer_profiles(taxpayer_id) ON DELETE CASCADE;


--
-- Name: taxpayer_profiles taxpayer_profiles_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.taxpayer_profiles
    ADD CONSTRAINT taxpayer_profiles_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

\unrestrict HzjLovPx4dk9ua0ySnuchjsq8uMkAMP6FdNWS7JduvpE5mmp5eNoKneWsHaF1kr

