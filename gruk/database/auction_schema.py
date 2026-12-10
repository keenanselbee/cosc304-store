"""Forward auction schema upgrades; content changes use the catalogue importer."""


def triple_class_allowance(cursor):
    # Retain existing 2x grants. The ordinary grant path supplies their missing
    # difference only when eligible for a queued/active demo, never at migration.
    cursor.execute('''ALTER TABLE auction_participant DROP CONSTRAINT CK_class_demo_bonus;
        ALTER TABLE auction_participant ADD CONSTRAINT CK_class_demo_bonus CHECK
        (classDemoBonus=0 OR (startingEars BETWEEN 40 AND 1000 AND
            (classDemoBonus=startingEars OR classDemoBonus=2*startingEars)));''')


def class_demo_actors(cursor):
    cursor.execute('''ALTER TABLE auction_participant ADD classDemoBonus int NOT NULL
        CONSTRAINT DF_class_demo_bonus DEFAULT 0,
        CONSTRAINT CK_class_demo_bonus CHECK (classDemoBonus=0 OR
            (classDemoBonus=startingEars AND classDemoBonus BETWEEN 40 AND 1000));''')
    # Extend the existing non-login ledger, retaining all keys, balances and awards.
    # Only the original ID/name checks change; money and seat constraints remain.
    checks = list(cursor.execute('''SELECT name,definition FROM sys.check_constraints
        WHERE parent_object_id=OBJECT_ID('auction_npc_participant')'''))
    for name, definition in checks:
        if 'npcId' in definition and ('Morg' in definition or '7' in definition):
            cursor.execute('ALTER TABLE auction_npc_participant DROP CONSTRAINT [' + name.replace(']', ']]') + ']')
    cursor.execute('''ALTER TABLE auction_npc_participant ADD CONSTRAINT CK_auction_actor_id
        CHECK (npcId BETWEEN 1 AND 49), CONSTRAINT CK_auction_actor_name
        CHECK (npcId>=8 OR (npcId=1 AND name='Morg') OR (npcId=2 AND name='Thrak')
            OR (npcId=3 AND name='Vesh') OR (npcId=4 AND name='Durn')
            OR (npcId=5 AND name='Nix') OR (npcId=6 AND name='Karr') OR (npcId=7 AND name='Zug'));''')


def deed_jobs(cursor):
    cursor.execute('''CREATE TABLE auction_deed_render (
        jobId bigint IDENTITY PRIMARY KEY,
        awardId int NULL REFERENCES auction_award(awardId),
        variant varchar(7) NOT NULL CHECK (variant IN ('preview','display','png')),
        status varchar(7) NOT NULL CHECK (status IN ('pending','working','ready','failed')),
        attempts tinyint NOT NULL DEFAULT 0 CHECK (attempts<=3),
        leaseToken uniqueidentifier NULL,
        leaseExpiresAt datetime2 NULL,
        renderKey char(64) COLLATE Latin1_General_100_BIN2 NULL,
        byteCount int NULL CHECK (byteCount BETWEEN 1 AND 16777216),
        errorCode varchar(24) NULL,
        createdAt datetime2 NOT NULL DEFAULT SYSUTCDATETIME(),
        updatedAt datetime2 NOT NULL DEFAULT SYSUTCDATETIME(),
        CHECK ((status='working' AND leaseToken IS NOT NULL AND leaseExpiresAt IS NOT NULL)
            OR (status<>'working' AND leaseToken IS NULL AND leaseExpiresAt IS NULL)),
        CHECK (status<>'ready' OR (renderKey IS NOT NULL AND byteCount IS NOT NULL)));
        CREATE UNIQUE INDEX UX_deed_award_variant ON auction_deed_render(awardId,variant)
            WHERE awardId IS NOT NULL;
        CREATE UNIQUE INDEX UX_deed_sample_variant ON auction_deed_render(variant)
            WHERE awardId IS NULL;
        CREATE INDEX IX_deed_pending ON auction_deed_render(status,createdAt)
            INCLUDE (attempts,leaseExpiresAt,variant);''')
    while cursor.nextset():
        pass


def shared_presentation(cursor):
    # Cosmetic snapshots are bounded; money, ownership and phase deadlines stay
    # in their existing typed columns. NULL preserves pre-upgrade room/lot data.
    cursor.execute('''ALTER TABLE auction_room ADD presentationState nvarchar(max) NULL
        CHECK (ISJSON(presentationState)=1 AND DATALENGTH(presentationState)<=131072);
        ALTER TABLE auction_round ADD dialogueState nvarchar(max) NULL
        CHECK (ISJSON(dialogueState)=1 AND DATALENGTH(dialogueState)<=32768),
        dialogueNextAt datetime2 NULL;''')
    while cursor.nextset():
        pass


def patron_recovery(cursor):
    cursor.execute('''CREATE TABLE auction_patron_history (
        eventId int NOT NULL,
        customerId int NOT NULL,
        misses tinyint NOT NULL DEFAULT 0 CHECK (misses<=2),
        lastGrantedNumber int NULL CHECK (lastGrantedNumber>0),
        queuedTest bit NOT NULL DEFAULT 0,
        PRIMARY KEY(eventId,customerId),
        FOREIGN KEY(eventId,customerId) REFERENCES auction_participant(eventId,customerId));
        CREATE TABLE auction_patron_decision (
        eventId int NOT NULL,
        roundId int NOT NULL,
        customerId int NOT NULL,
        completedNumber int NOT NULL CHECK (completedNumber>0),
        status varchar(9) NOT NULL CHECK (status IN ('passed','scheduled','cancelled','granted')),
        isTest bit NOT NULL,
        amount int NULL CHECK (amount BETWEEN 5 AND 500 AND amount%5=0),
        plannedAt datetime2 NOT NULL,
        startsAt datetime2 NULL,
        endsAt datetime2 NOT NULL,
        grantedAt datetime2 NULL,
        beforeBalance int NULL CHECK (beforeBalance BETWEEN 0 AND 1000000),
        afterBalance int NULL CHECK (afterBalance BETWEEN 0 AND 1000000),
        batchId int NULL,
        PRIMARY KEY(eventId,roundId,customerId),
        FOREIGN KEY(eventId,roundId) REFERENCES auction_round(eventId,roundId),
        FOREIGN KEY(eventId,customerId) REFERENCES auction_patron_history(eventId,customerId),
        FOREIGN KEY(eventId,batchId) REFERENCES auction_adjustment_batch(eventId,batchId),
        CHECK (endsAt>plannedAt),
        CHECK ((status='passed' AND amount IS NULL AND startsAt IS NULL AND isTest=0)
            OR (status<>'passed' AND amount IS NOT NULL AND startsAt IS NOT NULL AND startsAt>plannedAt AND startsAt<endsAt)),
        CHECK ((status='granted' AND grantedAt IS NOT NULL AND grantedAt>=startsAt AND grantedAt<endsAt
                AND beforeBalance IS NOT NULL AND afterBalance IS NOT NULL AND afterBalance=beforeBalance+amount AND batchId IS NOT NULL)
            OR (status<>'granted' AND grantedAt IS NULL AND beforeBalance IS NULL AND afterBalance IS NULL AND batchId IS NULL)));
        CREATE UNIQUE INDEX UX_auction_patron_batch ON auction_patron_decision(batchId) WHERE batchId IS NOT NULL;''')
    while cursor.nextset():
        pass


def scheduler_health(cursor):
    cursor.execute('''CREATE TABLE auction_scheduler_state (
        eventId int NOT NULL PRIMARY KEY REFERENCES auction_room(eventId),
        heartbeatAt datetime2 NULL,
        failedAt datetime2 NULL,
        errorCode varchar(32) NULL,
        CHECK ((failedAt IS NULL AND errorCode IS NULL) OR (failedAt IS NOT NULL AND errorCode IS NOT NULL)));
        INSERT INTO auction_scheduler_state(eventId) SELECT eventId FROM auction_room;''')


def npc_bidding(cursor):
    # Replace only the two old customer-only round checks, retaining every row.
    checks = list(cursor.execute('''SELECT name FROM sys.check_constraints
        WHERE parent_object_id=OBJECT_ID('auction_round') AND definition LIKE '%leaderId%' '''))
    if len(checks) != 2:
        raise ValueError('Unexpected auction leader constraints; no changes saved')
    for (name,) in checks:
        cursor.execute('ALTER TABLE auction_round DROP CONSTRAINT [' + name.replace(']', ']]') + ']')
    cursor.execute('ALTER TABLE auction_round ADD leaderNpcId tinyint NULL')
    cursor.execute('''ALTER TABLE auction_round ADD
        FOREIGN KEY (eventId,leaderNpcId) REFERENCES auction_npc_participant(eventId,npcId),
        CONSTRAINT CK_auction_round_leader CHECK (
            (leaderId IS NULL AND leaderNpcId IS NULL AND offer=0)
            OR (leaderId IS NOT NULL AND leaderNpcId IS NULL AND offer>=5)
            OR (leaderId IS NULL AND leaderNpcId IS NOT NULL AND offer>=5)),
        CONSTRAINT CK_auction_round_outcome CHECK (outcome IS NULL
            OR (outcome='sold' AND offer>=5 AND charge=offer)
            OR (outcome='unsold' AND offer=0 AND charge=0)
            OR (outcome='vanished' AND offer>=5 AND charge=0));''')
    cursor.execute('ALTER TABLE auction_bid ALTER COLUMN customerId int NULL')
    cursor.execute('ALTER TABLE auction_bid ADD npcId tinyint NULL')
    cursor.execute('''ALTER TABLE auction_bid ADD
        FOREIGN KEY (eventId,npcId) REFERENCES auction_npc_participant(eventId,npcId),
        CONSTRAINT CK_auction_bid_actor CHECK (
            (customerId IS NOT NULL AND npcId IS NULL) OR (customerId IS NULL AND npcId IS NOT NULL));
        CREATE TABLE auction_npc_round (
            eventId int NOT NULL,
            roundId int NOT NULL PRIMARY KEY,
            interest varchar(8) NOT NULL CHECK (interest IN ('low','moderate','high','highest')),
            policy varchar(32) NOT NULL,
            ceiling int NOT NULL CHECK (ceiling BETWEEN 0 AND 250),
            budget tinyint NOT NULL CHECK (budget<=15),
            attempts tinyint NOT NULL DEFAULT 0,
            delayMs int NOT NULL CHECK (delayMs BETWEEN 1000 AND 6000),
            quietMs int NOT NULL CHECK (quietMs IN (2000,5000)),
            chanceLow decimal(4,3) NOT NULL CHECK (chanceLow BETWEEN 0 AND 1),
            chanceMiddle decimal(4,3) NOT NULL CHECK (chanceMiddle BETWEEN 0 AND 1),
            chanceHigh decimal(4,3) NOT NULL CHECK (chanceHigh BETWEEN 0 AND 1),
            nextAt datetime2 NULL,
            lastBidAt datetime2 NULL,
            karrChance decimal(4,3) NOT NULL CHECK (karrChance BETWEEN 0 AND 1),
            karrCeiling int NOT NULL CHECK (karrCeiling IN (0,150)),
            karrBudget tinyint NOT NULL CHECK (karrBudget<=2),
            karrCounters tinyint NOT NULL DEFAULT 0,
            triggerBidId bigint NULL REFERENCES auction_bid(bidId),
            pendingAmount int NULL CHECK (pendingAmount BETWEEN 5 AND 150),
            pendingDue datetime2 NULL,
            UNIQUE(eventId,roundId),
            FOREIGN KEY(eventId,roundId) REFERENCES auction_round(eventId,roundId),
            CHECK (attempts<=budget AND karrCounters<=karrBudget),
            CHECK ((triggerBidId IS NULL AND pendingAmount IS NULL AND pendingDue IS NULL)
                OR (triggerBidId IS NOT NULL AND pendingAmount IS NOT NULL AND pendingDue IS NOT NULL)));
        CREATE TABLE auction_npc_cap (
            eventId int NOT NULL,
            roundId int NOT NULL,
            npcId tinyint NOT NULL,
            ceiling int NOT NULL CHECK (ceiling BETWEEN 0 AND 250),
            PRIMARY KEY(roundId,npcId),
            FOREIGN KEY(eventId,roundId) REFERENCES auction_npc_round(eventId,roundId),
            FOREIGN KEY(eventId,npcId) REFERENCES auction_npc_participant(eventId,npcId));''')
    while cursor.nextset():
        pass


def catalogue_and_awards(cursor):
    cursor.execute('''ALTER TABLE auction_item ADD
        deedContent nvarchar(4000) NULL CHECK (ISJSON(deedContent)=1),
        npcInterest varchar(8) NOT NULL DEFAULT 'low'
            CHECK (npcInterest IN ('low','moderate','high','highest')),
        unsoldComment nvarchar(240) NULL;
        CREATE TABLE auction_npc_participant (
        eventId int NOT NULL REFERENCES auction_event(eventId),
        npcId tinyint NOT NULL CHECK (npcId BETWEEN 1 AND 7),
        name nvarchar(24) NOT NULL,
        seat tinyint NOT NULL,
        startingEars int NOT NULL DEFAULT 100 CHECK (startingEars BETWEEN 0 AND 1000000),
        balance int NOT NULL DEFAULT 100 CHECK (balance BETWEEN 0 AND 1000000),
        isEligible bit NOT NULL DEFAULT 1,
        karrReadyAt datetime2 NULL,
        PRIMARY KEY (eventId,npcId),
        UNIQUE (eventId,seat),
        CHECK (seat=npcId-1),
        CHECK ((npcId=1 AND name='Morg') OR (npcId=2 AND name='Thrak')
            OR (npcId=3 AND name='Vesh') OR (npcId=4 AND name='Durn')
            OR (npcId=5 AND name='Nix') OR (npcId=6 AND name='Karr')
            OR (npcId=7 AND name='Zug')));
        INSERT INTO auction_npc_participant(eventId,npcId,name,seat)
            SELECT e.eventId,n.id,n.name,n.id-1 FROM auction_event e
            CROSS JOIN (VALUES(1,'Morg'),(2,'Thrak'),(3,'Vesh'),(4,'Durn'),
                (5,'Nix'),(6,'Karr'),(7,'Zug')) n(id,name);''')
    cursor.execute('''CREATE TABLE auction_award (
        awardId int IDENTITY PRIMARY KEY,
        eventId int NOT NULL,
        roundId int NULL,
        itemId int NOT NULL REFERENCES auction_item(itemId),
        customerId int NULL,
        npcId tinyint NULL,
        ownerName nvarchar(24) NOT NULL,
        source varchar(12) NOT NULL CHECK (source IN ('auction','admin_grant')),
        grantCustomerId int NULL REFERENCES customer(customerId),
        charge int NOT NULL CHECK (charge BETWEEN 0 AND 1000000),
        awardedAt datetime2 NOT NULL,
        deedId varchar(48) COLLATE Latin1_General_100_BIN2 NULL,
        resultSnapshot nvarchar(max) NOT NULL
            CHECK (ISJSON(resultSnapshot)=1 AND DATALENGTH(resultSnapshot)<=65536),
        FOREIGN KEY (eventId,roundId) REFERENCES auction_round(eventId,roundId),
        FOREIGN KEY (eventId,customerId) REFERENCES auction_participant(eventId,customerId),
        FOREIGN KEY (eventId,npcId) REFERENCES auction_npc_participant(eventId,npcId),
        CHECK ((customerId IS NOT NULL AND npcId IS NULL)
            OR (customerId IS NULL AND npcId IS NOT NULL)),
        CHECK ((source='auction' AND roundId IS NOT NULL AND grantCustomerId IS NULL AND charge>=5)
            OR (source='admin_grant' AND roundId IS NULL AND grantCustomerId IS NOT NULL AND charge=0)));
        CREATE UNIQUE INDEX UX_auction_award_round ON auction_award(eventId,roundId)
            WHERE roundId IS NOT NULL;
        CREATE UNIQUE INDEX UX_auction_award_deed ON auction_award(deedId) WHERE deedId IS NOT NULL;
        CREATE INDEX IX_auction_award_customer ON auction_award(customerId,awardId DESC);
        CREATE INDEX IX_auction_award_event_customer ON auction_award(eventId,customerId,awardId DESC);''')
    # Backfill ownership only. Never charge again or replace historical content
    # with today's catalogue/deed artwork. Existing round URLs remain valid.
    cursor.execute('''SET IDENTITY_INSERT auction_award ON;
        INSERT INTO auction_award(awardId,eventId,roundId,itemId,customerId,ownerName,
            source,charge,awardedAt,resultSnapshot)
        SELECT roundId,eventId,roundId,itemId,leaderId,leaderName,
            'auction',charge,settledAt,resultSnapshot FROM auction_round WHERE outcome='sold';
        SET IDENTITY_INSERT auction_award OFF;''')
    while cursor.nextset():
        pass


def room_lifecycle(cursor):
    # Migration 10 used an automatically named phase CHECK. Discover that one
    # constraint by its column; leave all unrelated room constraints intact.
    cursor.execute('''DECLARE @name sysname, @statement nvarchar(400);
        SELECT @name=c.name FROM sys.check_constraints c
        JOIN sys.columns col ON col.object_id=c.parent_object_id
            AND col.column_id=c.parent_column_id
        WHERE c.parent_object_id=OBJECT_ID('auction_room') AND col.name='phase';
        IF @name IS NULL THROW 51000, 'Missing auction room phase constraint', 1;
        SET @statement='ALTER TABLE auction_room DROP CONSTRAINT '+QUOTENAME(@name);
        EXEC(@statement);
        ALTER TABLE auction_room ADD CONSTRAINT CK_auction_room_phase
            CHECK (phase IN ('waiting','gathering','waking','introduction','bidding','celebration','results','sleeping'));
        ALTER TABLE auction_room ADD
            hasStarted bit NOT NULL DEFAULT 0,
            emptyDeadline datetime2 NULL,
            idleSleepSeconds int NULL CHECK (idleSleepSeconds BETWEEN 15 AND 300);
        EXEC('UPDATE auction_room SET hasStarted=1 WHERE EXISTS
            (SELECT 1 FROM auction_round r WHERE r.eventId=auction_room.eventId
                AND r.generation=auction_room.generation)');
        CREATE TABLE auction_host_operation (
            operationId int IDENTITY PRIMARY KEY,
            eventId int NOT NULL REFERENCES auction_room(eventId),
            adminCustomerId int NOT NULL REFERENCES customer(customerId),
            requestId varchar(80) COLLATE Latin1_General_100_BIN2 NOT NULL,
            action varchar(24) NOT NULL CHECK (action='reset_room'),
            status varchar(8) NOT NULL CHECK (status IN ('queued','applied')),
            acceptedAt datetime2 NOT NULL,
            appliedAt datetime2 NULL,
            UNIQUE (eventId,adminCustomerId,requestId),
            CHECK ((status='queued' AND appliedAt IS NULL)
                OR (status='applied' AND appliedAt IS NOT NULL)));
        CREATE INDEX IX_auction_host_operation_pending
            ON auction_host_operation(eventId,status,operationId);''')
    while cursor.nextset():
        pass


def balance_adjustments(cursor):
    # Replace only the operation's action/status checks from schema 12.
    checks = list(cursor.execute('''SELECT name FROM sys.check_constraints
        WHERE parent_object_id=OBJECT_ID('auction_host_operation')
        AND (parent_column_id IN (COLUMNPROPERTY(OBJECT_ID('auction_host_operation'),'action','ColumnId'),
            COLUMNPROPERTY(OBJECT_ID('auction_host_operation'),'status','ColumnId'))
            OR definition LIKE '%[[]appliedAt]%')'''))
    if len(checks) != 3:
        raise ValueError('Incomplete host operation checks; no changes saved')
    for (name,) in checks:
        cursor.execute('ALTER TABLE auction_host_operation DROP CONSTRAINT [' + name.replace(']', ']]') + ']')
    cursor.execute('''ALTER TABLE auction_host_operation ADD error nvarchar(160) NULL;
        ALTER TABLE auction_host_operation ADD
            CONSTRAINT CK_auction_operation_action CHECK (action IN ('reset_room','adjust_balances')),
            CONSTRAINT CK_auction_operation_status CHECK (status IN ('queued','applied','failed')),
            CONSTRAINT CK_auction_operation_completed CHECK
                ((status='queued' AND appliedAt IS NULL) OR (status IN ('applied','failed') AND appliedAt IS NOT NULL)),
            CONSTRAINT UQ_auction_operation_event UNIQUE (eventId,operationId,adminCustomerId);
        CREATE TABLE auction_adjustment_batch (
            batchId int IDENTITY PRIMARY KEY,
            eventId int NOT NULL REFERENCES auction_room(eventId),
            operationId int NULL,
            adminCustomerId int NULL,
            roundId int NULL,
            source varchar(12) NOT NULL CHECK (source IN ('admin','npc_funding','patron')),
            operationKey varchar(80) COLLATE Latin1_General_100_BIN2 NOT NULL,
            mode varchar(12) NOT NULL CHECK (mode IN ('grant','reset','npc_refill','top_up','patron')),
            amount int NOT NULL CHECK (amount BETWEEN 0 AND 100000),
            reason nvarchar(160) NOT NULL,
            status varchar(8) NOT NULL CHECK (status IN ('queued','applied','failed')),
            acceptedAt datetime2 NOT NULL,
            appliedAt datetime2 NULL,
            error nvarchar(160) NULL,
            UNIQUE (eventId,batchId),
            UNIQUE (eventId,source,operationKey),
            FOREIGN KEY (eventId,operationId,adminCustomerId)
                REFERENCES auction_host_operation(eventId,operationId,adminCustomerId),
            FOREIGN KEY (eventId,roundId) REFERENCES auction_round(eventId,roundId),
            CHECK ((source='admin' AND operationId IS NOT NULL AND adminCustomerId IS NOT NULL AND roundId IS NULL
                    AND mode IN ('grant','reset','npc_refill'))
                OR (source='npc_funding' AND operationId IS NULL AND adminCustomerId IS NULL AND roundId IS NOT NULL AND mode='top_up')
                OR (source='patron' AND operationId IS NULL AND adminCustomerId IS NULL AND roundId IS NOT NULL AND mode='patron')),
            CHECK ((status='queued' AND appliedAt IS NULL) OR (status IN ('applied','failed') AND appliedAt IS NOT NULL)),
            CHECK ((mode IN ('grant','patron') AND amount>0) OR (mode IN ('reset','npc_refill','top_up') AND amount=0)));
        CREATE UNIQUE INDEX UX_auction_adjustment_operation ON auction_adjustment_batch(operationId)
            WHERE operationId IS NOT NULL;
        CREATE TABLE auction_adjustment_row (
            rowId int IDENTITY PRIMARY KEY,
            eventId int NOT NULL,
            batchId int NOT NULL,
            customerId int NULL,
            npcId tinyint NULL,
            targetBalance int NULL CHECK (targetBalance BETWEEN 0 AND 1000000),
            beforeBalance int NULL CHECK (beforeBalance BETWEEN 0 AND 1000000),
            afterBalance int NULL CHECK (afterBalance BETWEEN 0 AND 1000000),
            FOREIGN KEY (eventId,batchId) REFERENCES auction_adjustment_batch(eventId,batchId),
            FOREIGN KEY (eventId,customerId) REFERENCES auction_participant(eventId,customerId),
            FOREIGN KEY (eventId,npcId) REFERENCES auction_npc_participant(eventId,npcId),
            CHECK ((customerId IS NOT NULL AND npcId IS NULL) OR (customerId IS NULL AND npcId IS NOT NULL)),
            CHECK ((beforeBalance IS NULL AND afterBalance IS NULL)
                OR (beforeBalance IS NOT NULL AND afterBalance IS NOT NULL)));
        CREATE UNIQUE INDEX UX_auction_adjustment_customer ON auction_adjustment_row(batchId,customerId)
            WHERE customerId IS NOT NULL;
        CREATE UNIQUE INDEX UX_auction_adjustment_npc ON auction_adjustment_row(batchId,npcId)
            WHERE npcId IS NOT NULL;''')
    while cursor.nextset():
        pass
