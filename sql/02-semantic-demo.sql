SET NAMES utf8mb4;
START TRANSACTION;
SET @lf_now = CONCAT(DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-%dT%H:%i:%s'), 'Z');
INSERT INTO users(username,display_name,password_hash,role,created_at) VALUES('semantic_finder','语义演示拾物者','210000:aJG3Bliu17aP2duUMnKAGA==:YbKdGpvcymCoJ0u65SEL+j48NHjSGxwMGBICM7iuWng=','USER',@lf_now) ON DUPLICATE KEY UPDATE id=LAST_INSERT_ID(id);
SET @lf_finder = LAST_INSERT_ID();
INSERT INTO users(username,display_name,password_hash,role,created_at) VALUES('semantic_owner','语义演示失主','210000:aJG3Bliu17aP2duUMnKAGA==:YbKdGpvcymCoJ0u65SEL+j48NHjSGxwMGBICM7iuWng=','USER',@lf_now) ON DUPLICATE KEY UPDATE id=LAST_INSERT_ID(id);
SET @lf_owner = LAST_INSERT_ID();
SELECT id FROM users WHERE id IN (@lf_finder,@lf_owner) ORDER BY id FOR UPDATE;
INSERT INTO items(owner_id,type,title,category,description,location,event_date,contact,hidden_features,status,created_at,updated_at)
SELECT @lf_finder,'FOUND','保温杯','水杯餐具','蓝色运动款，长圆筒形，瓶身有刻度，旋盖密封，装饮用水。','图书馆二楼',CURRENT_DATE(),'虚构演示，请联系站内管理员','semantic-v1:drink:FOUND','OPEN',@lf_now,@lf_now
WHERE NOT EXISTS(SELECT 1 FROM items WHERE owner_id=@lf_finder AND hidden_features='semantic-v1:drink:FOUND');
INSERT INTO items(owner_id,type,title,category,description,location,event_date,contact,hidden_features,status,created_at,updated_at)
SELECT @lf_owner,'LOST','水瓶','水杯餐具','在校内遗失了一件日常用品，想寻找相似的招领记录。','图书馆二楼',CURRENT_DATE(),'虚构演示，请联系站内管理员','semantic-v1:drink:LOST','OPEN',@lf_now,@lf_now
WHERE NOT EXISTS(SELECT 1 FROM items WHERE owner_id=@lf_owner AND hidden_features='semantic-v1:drink:LOST');
INSERT INTO items(owner_id,type,title,category,description,location,event_date,contact,hidden_features,status,created_at,updated_at)
SELECT @lf_finder,'FOUND','折叠伞','雨伞','黑色三折款，弯柄带挂绳，撑开后能挡住头顶的降水。','图书馆二楼',CURRENT_DATE(),'虚构演示，请联系站内管理员','semantic-v1:rain:FOUND','OPEN',@lf_now,@lf_now
WHERE NOT EXISTS(SELECT 1 FROM items WHERE owner_id=@lf_finder AND hidden_features='semantic-v1:rain:FOUND');
INSERT INTO items(owner_id,type,title,category,description,location,event_date,contact,hidden_features,status,created_at,updated_at)
SELECT @lf_owner,'LOST','雨遮','雨伞','在校内遗失了一件日常用品，想寻找相似的招领记录。','图书馆二楼',CURRENT_DATE(),'虚构演示，请联系站内管理员','semantic-v1:rain:LOST','OPEN',@lf_now,@lf_now
WHERE NOT EXISTS(SELECT 1 FROM items WHERE owner_id=@lf_owner AND hidden_features='semantic-v1:rain:LOST');
INSERT INTO items(owner_id,type,title,category,description,location,event_date,contact,hidden_features,status,created_at,updated_at)
SELECT @lf_finder,'FOUND','银行卡','证件卡片','蓝色塑料长方片，带金融机构标志与芯片，个人信息未公开。','图书馆二楼',CURRENT_DATE(),'虚构演示，请联系站内管理员','semantic-v1:bank:FOUND','OPEN',@lf_now,@lf_now
WHERE NOT EXISTS(SELECT 1 FROM items WHERE owner_id=@lf_finder AND hidden_features='semantic-v1:bank:FOUND');
INSERT INTO items(owner_id,type,title,category,description,location,event_date,contact,hidden_features,status,created_at,updated_at)
SELECT @lf_owner,'LOST','储蓄凭证','证件卡片','在校内遗失了一件日常用品，想寻找相似的招领记录。','图书馆二楼',CURRENT_DATE(),'虚构演示，请联系站内管理员','semantic-v1:bank:LOST','OPEN',@lf_now,@lf_now
WHERE NOT EXISTS(SELECT 1 FROM items WHERE owner_id=@lf_owner AND hidden_features='semantic-v1:bank:LOST');
INSERT INTO items(owner_id,type,title,category,description,location,event_date,contact,hidden_features,status,created_at,updated_at)
SELECT @lf_finder,'FOUND','手账簿','书籍文具','用来记录日常琐事、工作安排和课堂笔记的纸本，棕色封皮。','图书馆二楼',CURRENT_DATE(),'虚构演示，请联系站内管理员','semantic-v1:notes:FOUND','OPEN',@lf_now,@lf_now
WHERE NOT EXISTS(SELECT 1 FROM items WHERE owner_id=@lf_finder AND hidden_features='semantic-v1:notes:FOUND');
INSERT INTO items(owner_id,type,title,category,description,location,event_date,contact,hidden_features,status,created_at,updated_at)
SELECT @lf_owner,'LOST','记事册','书籍文具','在校内遗失了一件日常用品，想寻找相似的招领记录。','图书馆二楼',CURRENT_DATE(),'虚构演示，请联系站内管理员','semantic-v1:notes:LOST','OPEN',@lf_now,@lf_now
WHERE NOT EXISTS(SELECT 1 FROM items WHERE owner_id=@lf_owner AND hidden_features='semantic-v1:notes:LOST');
COMMIT;
