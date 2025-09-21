select count(distinct sym) from tbldhan


create table json_test(
    id int auto_increment primary key,
    data json
);

insert into json_test(data) values('{"name": "John", "age": 30, "city": "New York"}');
insert into json_test(data) values('{"name": "Jane", "age": 25, "city": "Los Angeles"}');
insert into json_test(data) values('{"name": "Mike", "age": 35, "city": "Chicago"}');

update json_test set data = JSON_SET(data, '$.age', 31) where JSON_EXTRACT(data, '$.name') = 'John';

-- Insert a new property (e.g., "email") into all JSON objects
update json_test set data = JSON_SET(data, '$.email', 'unknown@example.com');

-- Delete a property (e.g., "city") from all JSON objects
update json_test set data = JSON_REMOVE(data, '$.city');

select * from json_test where JSON_EXTRACT(data, '$.nickname') = 'Johnny';

UPDATE json_test
SET data = JSON_REMOVE(
             JSON_SET(data, '$.full_name', JSON_EXTRACT(data, '$.name')),
             '$.name'
         );

----- nested JSON

INSERT INTO json_test(data) VALUES (
  '{
    "name": "Alice",
    "age": 28,
    "address": {
      "street": "123 Main St",
      "city": "Mumbai",
      "zip": "400001"
    },
    "contacts": [
      {"type": "email", "value": "alice@example.com"},
      {"type": "phone", "value": "+91-1234567890"}
    ]
  }'
);



CREATE TABLE "ictradefo" 
(
   "id" INTEGER PRIMARY KEY AUTOINCREMENT,
  "tdate" TEXT,
  "cont" TEXT,
  "exg" TEXT,
  "act" TEXT,
  "qty" INTEGER,
  "ltp" REAL,
  "avg" REAL,
  "val" REAL,
  "oref" TEXT,
  "stt" REAL,
  "trnch" REAL,
  "sduty" REAL,
  "sebitc" REAL,
  "brk" REAL,
  "stb" REAL,
  "totch" REAL
);

alter table ictradefo add column "status" TEXT;