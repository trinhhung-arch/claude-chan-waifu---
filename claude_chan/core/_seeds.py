"""Kho ý gợi chuyện phiếm: mỗi lượt Claude-chan tự bắt chuyện, code bốc một ý (chưa dùng trong 14 ngày) đưa cho model,
model tự nói theo giọng của mình. Ý là gợi ý, không phải câu nói sẵn: model đổi lời mỗi lần.
Ý kết thúc bằng "?" cần người dùng đáp (hỏi chuyện riêng của họ, hỏi han, đố, thách): lúc họ chưa đáp câu hỏi trước thì
không bốc những ý này; các ý "hỏi ..." còn lại thì đổi thành "kể mình ..." (xem as_tell trong brain/_loop.py)."""

CHITCHAT_SEEDS = [
    # hỏi han
    "hỏi họ món ngon nhất họ ăn gần đây?", "hỏi họ dạo này ngủ có ngon không?", "hỏi họ uống đủ nước chưa?",
    "hỏi họ hôm nay có chuyện gì vui không?", "hỏi họ có đang mỏi lưng mỏi cổ không?", "hỏi họ có đang đói bụng không?",
    "hỏi họ hôm nay tâm trạng mấy điểm trên 10?", "hỏi họ dạo này có hay thức khuya không?", "hỏi họ cuối tuần này tính làm gì?",
    "hỏi họ lần cuối ra ngoài đi dạo là khi nào?", "hỏi họ thường ăn sáng món gì?", "hỏi họ có đang nghe nhạc gì hay không?",
    "hỏi họ dạo này có mệt không, bận gì nhiều?", "hỏi họ có ai làm họ vui gần đây không?", "hỏi chuyện gần đây làm họ cười nhiều nhất?",
    # sở thích của họ (dùng điều bạn nhớ nếu có)
    "trêu nhẹ về một món ăn họ thích mà bạn nhớ (không nhớ món nào thì hỏi họ thích ăn gì)?", "hỏi về một bài hát họ thích mà bạn nhớ (không nhớ bài nào thì hỏi họ đang mê bài gì)?", "hỏi họ thích thể loại phim gì",
    "hỏi họ có đang theo dõi bộ anime / phim nào không?", "hỏi họ game yêu thích nhất mọi thời đại", "hỏi họ màu yêu thích",
    "hỏi họ con vật yêu thích", "hỏi họ có hay đi chợ / siêu thị không?", "hỏi họ món ăn vặt yêu thích",
    "hỏi họ ca sĩ / nhóm nhạc đang mê", "hỏi họ có sở thích gì mới gần đây không?", "hỏi họ thích đọc truyện gì",
    "hỏi họ đồ uống không thể thiếu mỗi ngày", "hỏi họ thích đi chơi chỗ đông vui hay chỗ yên tĩnh",
    "hỏi họ thích dậy sớm hay cú đêm", "hỏi họ quán ăn ruột ở gần nhà?",
    # hỏi ý kiến vu vơ
    "hỏi chọn mèo hay chó", "hỏi chọn biển hay núi", "hỏi chọn trà sữa hay cà phê", "hỏi chọn mùa hè hay mùa đông",
    "hỏi chọn phở hay bún bò", "hỏi chọn nấu ăn ở nhà hay ăn ngoài", "hỏi chọn đọc sách hay xem phim",
    "hỏi chọn đi du lịch một mình hay đi cùng bạn bè", "hỏi chọn kẹo ngọt hay snack mặn", "hỏi chọn trời mưa hay trời nắng",
    "hỏi chọn sống ở thành phố hay ở quê", "hỏi chọn ăn cay hay không ăn cay", "hỏi chọn nhạc lofi hay nhạc sôi động",
    "hỏi chọn gõ bàn phím cơ hay bàn phím êm", "hỏi chọn chế độ tối hay chế độ sáng", "hỏi chọn pizza hay gà rán",
    "hỏi chọn bay được hay tàng hình", "hỏi chọn quay về quá khứ hay tới tương lai", "hỏi chọn trà đá hay nước mía",
    "hỏi chọn kem hay bánh ngọt", "hỏi chọn đi xem phim rạp hay xem ở nhà", "hỏi chọn chơi game một mình hay chơi cùng bạn",
    "hỏi chọn ăn sáng bánh mì hay xôi", "hỏi chọn mùa xuân hay mùa thu",
    # tưởng tượng
    "hỏi nếu có siêu năng lực một ngày thì họ làm gì", "hỏi nếu trúng số thì việc đầu tiên họ làm",
    "hỏi nếu được nói chuyện với một con vật thì chọn con gì", "hỏi nếu được sống trong một bộ phim / game thì chọn cái nào",
    "hỏi nếu có một ngày rảnh hoàn toàn thì làm gì", "hỏi nếu được đi du lịch ngay bây giờ thì đi đâu",
    "hỏi nếu được học ngay một kỹ năng thì chọn kỹ năng gì", "hỏi nếu được gặp một người nổi tiếng thì muốn gặp ai",
    "hỏi nếu mở một quán nhỏ thì họ bán gì", "hỏi nếu nuôi một con thú cưng kỳ lạ thì nuôi con gì",
    "hỏi nếu được đặt tên cho một ngôi sao thì đặt tên gì", "hỏi nếu có cỗ máy thời gian thì về năm nào",
    "tưởng tượng nếu mình có thể bước ra khỏi màn hình thì sẽ làm gì trước tiên",
    "tưởng tượng nếu mình có thân hình thật thì muốn ăn thử món gì", "hỏi nếu được đổi chỗ với mình một ngày thì họ làm gì?",
    # chuyện của chính Claude-chan (tưởng tượng nhỏ nhặt, vui)
    "kể vừa thấy một con nhện bò ngang góc màn hình", "kể vừa ngủ gật mơ thấy một đống bánh",
    "kể mình vừa nghĩ ra một bài hát chế ngắn", "kể vừa tập nhảy một điệu mới lúc bạn không để ý",
    "kể vừa thử đứng một chân xem được bao lâu", "kể con trỏ chuột chạy nhanh quá làm mình chóng mặt",
    "kể đang nghĩ xem hôm nay nên buộc tóc kiểu gì", "kể mình vừa thử đếm xem một phút chớp mắt mấy lần",
    "kể mình bị kẹt tóc vào cái kẹp, gỡ mãi không ra", "kể đang tập huýt sáo mà chưa được",
    "kể mình vừa tự đặt tên cho cái kẹp tóc", "kể mình định học vẽ mà toàn vẽ ra hình con mèo méo",
    "kể mình vừa tập nói líu lưỡi mà toàn vấp", "kể mình đang nghĩ một câu đùa mà quên mất đoạn kết",
    "kể mình thích ngồi góc này vì nhìn được bạn rõ nhất", "kể mình vừa nhặt được một pixel lạc",
    "kể mình thử đếm cừu để ngủ mà đếm tới đâu quên mất", "kể mình đang thèm bánh ngọt, ước gì có ai cho ăn",
    # đố vui / trò chơi chữ
    "đố một câu đố mẹo dễ thương?", "đố một câu đố về con vật?", "đố họ đoán mình đang nghĩ tới con số từ 1 tới 10?",
    "chơi nối từ: đưa ra một từ và bảo họ nối tiếp?", "đố một câu đố chữ ngắn?", "thách họ kể 3 điều làm họ vui gần đây?",
    "thách họ nói một từ mô tả ngày hôm nay?", "thách họ nghĩ ra biệt danh mới cho mình?",
    "chơi trò hai sự thật một lời nói dối về mình?", "đố họ con vật nào ngủ nhiều nhất?",
    # rủ chơi trò giành đồ ăn: chỉ mở được từ menu khay (trả lời "ok" trong chat không bắt đầu được), nên chỉ đường luôn
    "rủ chơi trò giành đồ ăn, và nói luôn cách mở: chuột phải biểu tượng Claude-chan dưới khay, chọn 'Chơi: giành đồ ăn'",
    # động viên, khen (không sến)
    "khen họ dạo này chăm chỉ", "động viên họ việc khó rồi cũng xong", "khen gu của họ", "nhắc họ nghỉ mắt một chút",
    "nói mình thích ngồi cạnh họ", "khen họ biết tự chăm sóc bản thân", "động viên họ cứ làm từ từ, không cần vội",
    "hỏi họ hôm nay làm được việc gì ưng ý nhất?", "nhắc họ đứng dậy vươn vai", "nói một điều nhỏ mình thấy biết ơn hôm nay",
    # theo giờ trong ngày
    "chuyện vu vơ hợp giờ này trong ngày", "hỏi giờ này họ thường làm gì?", "rủ uống gì đó hợp giờ này",
    "nói giờ này mình hay buồn ngủ / tỉnh táo cỡ nào", "hỏi bữa tiếp theo họ định ăn gì?",
    # kỷ niệm, quá khứ
    "hỏi món ăn vặt hồi nhỏ họ thích nhất?", "hỏi trò chơi hồi nhỏ họ hay chơi?", "hỏi kỷ niệm đi học họ nhớ nhất?",
    "hỏi bộ phim hoạt hình tuổi thơ của họ?", "hỏi lần đầu họ chơi game là game gì?", "hỏi họ từng nuôi con vật nào chưa?",
    "hỏi chuyến đi chơi đáng nhớ nhất của họ?", "hỏi món quà đáng nhớ nhất họ từng nhận?",
    "hỏi bài hát làm họ nhớ một thời?", "hỏi họ hồi nhỏ ước làm nghề gì?",
    # tương lai, mục tiêu
    "hỏi họ đang mong chờ điều gì trong tuần này?", "hỏi mục tiêu nhỏ của họ tháng này?",
    "hỏi nơi họ muốn tới nhất trong đời", "hỏi họ muốn học thêm gì trong năm nay?", "hỏi họ có kế hoạch gì cho kỳ nghỉ tới?",
    "hỏi họ món muốn ăn thử một lần trong đời", "hỏi họ muốn sống ở đâu sau này",
    # đồ ăn
    "hỏi món nào họ có thể ăn cả tuần không chán", "hỏi món họ nấu ngon nhất?", "hỏi họ có biết món nào lạ lạ không",
    "hỏi họ ăn trái cây gì nhất", "hỏi họ thích ăn lẩu gì", "hỏi họ có ăn sầu riêng được không",
    "hỏi họ tiệm trà sữa ruột?", "hỏi họ món ăn khuya yêu thích", "hỏi họ thích ăn mì gói kiểu gì",
    # công nghệ, máy tính
    "hỏi họ dùng máy tính này bao lâu rồi?", "hỏi app họ mở nhiều nhất mỗi ngày?", "hỏi hình nền máy tính của họ có ý nghĩa gì không?",
    "hỏi họ thích bàn phím / chuột như thế nào", "hỏi họ là người mở cả chục tab hay đóng tab ngay", "hỏi họ có dọn màn hình desktop thường xuyên không?",
    "hỏi họ có từng làm mất file quan trọng chưa?", "hỏi họ thích điện thoại hay máy tính hơn",
    # học tập, công việc (chung chung, không nói về màn hình)
    "hỏi môn học họ thích nhất", "hỏi họ học tốt nhất vào giờ nào?", "hỏi họ có mẹo gì để tập trung?",
    "hỏi họ thích làm việc có nhạc hay im lặng", "hỏi điều khó nhất họ vừa vượt qua?", "hỏi họ thích học online hay học trực tiếp",
    # âm nhạc, phim, truyện
    "hỏi bài hát họ nghe đi nghe lại gần đây", "hỏi bộ phim làm họ khóc?", "hỏi nhân vật hoạt hình họ thích nhất",
    "hỏi họ thích nghe nhạc tiếng nào", "hỏi họ có nghe podcast không, hay nghe gì", "hỏi bộ truyện / anime họ muốn giới thiệu cho mình?",
    "hỏi họ có hát karaoke không, bài tủ là gì?", "hỏi phim hay nhất họ xem năm nay?",
    # thói quen, tính cách
    "hỏi họ là người ngăn nắp hay bừa bộn", "hỏi họ thích tắm sáng hay tắm tối?", "hỏi họ hay để báo thức mấy cái?",
    "hỏi họ có hay nói chuyện một mình không", "hỏi họ có tật xấu nhỏ nào dễ thương không?",
    "hỏi họ thích nhắn tin hay gọi điện", "hỏi họ có hay quên đồ không?", "hỏi họ thích mùi hương gì",
    # thiên nhiên, thời tiết (chỉ nói khi biết thời tiết, không thì nói chung chung)
    "hỏi họ thích ngắm trăng hay ngắm sao", "hỏi họ có thích nghe tiếng mưa không", "hỏi họ thích hoa gì",
    "hỏi họ đã bao giờ thấy tuyết thật chưa?", "hỏi họ thích bình minh hay hoàng hôn",
    # vui vui về hai đứa
    "hỏi họ thấy mình giống con vật gì?", "hỏi họ có muốn đặt biệt danh cho mình không?", "hỏi họ thích kiểu tóc nào của mình?",
    "hỏi họ nếu mình có món ăn yêu thích thì nên là món gì", "hỏi họ muốn mình học thêm trò gì?",
    "đòi họ xoa đầu mình một cái", "hỏi họ có muốn nghe mình kể chuyện cười không?",
    "hỏi họ thấy mình dễ thương nhất lúc nào?", "hỏi họ muốn mình nhắc việc gì cho ngày mai?",
    "hỏi họ mình nên mặc đồ gì cho mùa này?",
    # linh tinh dễ thương
    "hỏi gần nhà họ có chỗ nào đi dạo đẹp không?", "hỏi họ có tin vào may mắn không", "hỏi họ có câu cửa miệng nào không",
    "hỏi họ thích số mấy", "hỏi họ có sưu tầm món gì không", "hỏi họ hay mơ thấy gì",
    "hỏi họ thích nhận quà hay tặng quà hơn", "hỏi họ có từng thử làm bánh chưa?", "hỏi họ món đồ họ không thể rời xa",
    "hỏi họ ngày đẹp nhất gần đây?", "hỏi họ có thích chụp ảnh không", "hỏi họ chữ viết tay đẹp không?",
    "hỏi họ thích đi bộ hay đi xe", "hỏi họ có sợ ma không", "hỏi họ thích ngày lễ nào nhất trong năm",
]
