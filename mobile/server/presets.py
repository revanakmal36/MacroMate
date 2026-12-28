"""Curated Indonesian meal combo presets (bilingual ID/EN) for 1-tap logging."""

INDONESIAN_PRESETS = [
    # === SARAPAN (Breakfast) ===
    {
        "id": "preset_bubur_ayam",
        "category": "breakfast",
        "name_id": "Bubur Ayam Komplit",
        "name_en": "Complete Chicken Congee (Bubur Ayam)",
        "portion_id": "1 mangkuk sedang",
        "portion_en": "1 medium bowl",
        "components": [
            {"name_id": "Bubur beras putih", "name_en": "White rice congee", "weight_g": 250, "calories": 175, "carbs_g": 38.0, "protein_g": 3.5, "fat_g": 0.5, "fiber_g": 0.8},
            {"name_id": "Ayam suwir", "name_en": "Shredded chicken", "weight_g": 45, "calories": 75, "carbs_g": 0.0, "protein_g": 13.5, "fat_g": 2.0, "fiber_g": 0.0},
            {"name_id": "Cakwe, kacang kedelai & kerupuk", "name_en": "Fried cruller, soybeans & crackers", "weight_g": 35, "calories": 145, "carbs_g": 17.0, "protein_g": 3.5, "fat_g": 7.0, "fiber_g": 1.2},
        ],
    },
    {
        "id": "preset_nasi_uduk_telur",
        "category": "breakfast",
        "name_id": "Nasi Uduk + Telur Balado + Orek Tempe",
        "name_en": "Coconut Rice (Nasi Uduk) + Balado Egg + Sweet Tempeh",
        "portion_id": "1 porsi",
        "portion_en": "1 serving",
        "components": [
            {"name_id": "Nasi uduk", "name_en": "Coconut rice (Nasi uduk)", "weight_g": 180, "calories": 295, "carbs_g": 52.0, "protein_g": 5.0, "fat_g": 7.5, "fiber_g": 1.0},
            {"name_id": "Telur balado", "name_en": "Spicy balado egg", "weight_g": 65, "calories": 125, "carbs_g": 3.5, "protein_g": 6.5, "fat_g": 9.5, "fiber_g": 0.5},
            {"name_id": "Orek tempe", "name_en": "Sweet soy tempeh (Orek tempe)", "weight_g": 45, "calories": 105, "carbs_g": 9.0, "protein_g": 6.5, "fat_g": 5.0, "fiber_g": 2.0},
        ],
    },
    {
        "id": "preset_lontong_sayur",
        "category": "breakfast",
        "name_id": "Lontong Sayur + Telur Rebus",
        "name_en": "Rice Cake Curry (Lontong Sayur) + Boiled Egg",
        "portion_id": "1 mangkuk",
        "portion_en": "1 bowl",
        "components": [
            {"name_id": "Lontong", "name_en": "Compressed rice cake (Lontong)", "weight_g": 160, "calories": 215, "carbs_g": 46.0, "protein_g": 4.0, "fat_g": 0.6, "fiber_g": 0.8},
            {"name_id": "Sayur labu siam kuah santan", "name_en": "Chayote in coconut curry", "weight_g": 150, "calories": 135, "carbs_g": 9.0, "protein_g": 2.5, "fat_g": 10.0, "fiber_g": 2.5},
            {"name_id": "Telur rebus", "name_en": "Boiled egg", "weight_g": 50, "calories": 78, "carbs_g": 0.6, "protein_g": 6.3, "fat_g": 5.3, "fiber_g": 0.0},
        ],
    },
    {
        "id": "preset_nasi_kuning_ayam",
        "category": "breakfast",
        "name_id": "Nasi Kuning + Ayam Suwir + Telur Dadar",
        "name_en": "Turmeric Rice (Nasi Kuning) + Chicken + Omelette",
        "portion_id": "1 porsi",
        "portion_en": "1 serving",
        "components": [
            {"name_id": "Nasi kuning", "name_en": "Turmeric coconut rice", "weight_g": 180, "calories": 290, "carbs_g": 51.0, "protein_g": 5.0, "fat_g": 7.0, "fiber_g": 1.0},
            {"name_id": "Ayam suwir & telur dadar iris", "name_en": "Shredded chicken & sliced omelette", "weight_g": 75, "calories": 145, "carbs_g": 2.0, "protein_g": 14.0, "fat_g": 9.0, "fiber_g": 0.0},
            {"name_id": "Kering tempe & sambal", "name_en": "Crispy tempeh & sambal", "weight_g": 35, "calories": 95, "carbs_g": 8.0, "protein_g": 4.5, "fat_g": 5.0, "fiber_g": 1.5},
        ],
    },
    {
        "id": "preset_roti_telur_kopi",
        "category": "breakfast",
        "name_id": "Sarapan Praktis: 2 Roti Gandum + 2 Telur Rebus",
        "name_en": "Quick Breakfast: 2 Whole Wheat Toast + 2 Boiled Eggs",
        "portion_id": "1 set",
        "portion_en": "1 set",
        "components": [
            {"name_id": "Roti tawar gandum (2 lembar)", "name_en": "Whole wheat bread (2 slices)", "weight_g": 70, "calories": 175, "carbs_g": 30.0, "protein_g": 7.5, "fat_g": 2.5, "fiber_g": 4.2},
            {"name_id": "Telur ayam rebus (2 butir)", "name_en": "Boiled chicken eggs (2 pcs)", "weight_g": 100, "calories": 155, "carbs_g": 1.1, "protein_g": 12.6, "fat_g": 10.6, "fiber_g": 0.0},
        ],
    },
    {
        "id": "preset_oatmeal_pisang",
        "category": "breakfast",
        "name_id": "Oatmeal Susu + Pisang",
        "name_en": "Milk Oatmeal + Banana",
        "portion_id": "1 mangkuk",
        "portion_en": "1 bowl",
        "components": [
            {"name_id": "Oats kering dimasak", "name_en": "Rolled oats (dry weight)", "weight_g": 50, "calories": 190, "carbs_g": 33.0, "protein_g": 6.8, "fat_g": 3.5, "fiber_g": 5.0},
            {"name_id": "Susu rendah lemak", "name_en": "Low-fat milk", "weight_g": 150, "calories": 65, "carbs_g": 7.5, "protein_g": 5.0, "fat_g": 1.5, "fiber_g": 0.0},
            {"name_id": "Pisang ambon (1 buah)", "name_en": "Banana (1 medium)", "weight_g": 100, "calories": 89, "carbs_g": 22.8, "protein_g": 1.1, "fat_g": 0.3, "fiber_g": 2.6},
        ],
    },

    # === MAKAN UTAMA (Main: Padang, Warteg, Nusantara, High-Protein) ===
    {
        "id": "preset_nasi_padang_rendang",
        "category": "main",
        "name_id": "Nasi Padang Rendang + Daun Singkong",
        "name_en": "Nasi Padang Beef Rendang + Cassava Leaves",
        "portion_id": "1 porsi",
        "portion_en": "1 plate",
        "components": [
            {"name_id": "Nasi putih", "name_en": "Cooked white rice", "weight_g": 200, "calories": 260, "carbs_g": 56.0, "protein_g": 5.4, "fat_g": 0.6, "fiber_g": 0.8},
            {"name_id": "Rendang daging sapi", "name_en": "Beef rendang", "weight_g": 90, "calories": 225, "carbs_g": 5.0, "protein_g": 18.0, "fat_g": 15.0, "fiber_g": 1.0},
            {"name_id": "Daun singkong rebus + kuah gulai + sambal ijo", "name_en": "Cassava leaves, curry gravy & green sambal", "weight_g": 100, "calories": 165, "carbs_g": 9.0, "protein_g": 4.0, "fat_g": 12.5, "fiber_g": 3.2},
        ],
    },
    {
        "id": "preset_nasi_padang_ayam_bakar",
        "category": "main",
        "name_id": "Nasi Padang Ayam Bakar + Sayur Nangka",
        "name_en": "Nasi Padang Grilled Chicken + Jackfruit Curry",
        "portion_id": "1 porsi",
        "portion_en": "1 plate",
        "components": [
            {"name_id": "Nasi putih", "name_en": "Cooked white rice", "weight_g": 200, "calories": 260, "carbs_g": 56.0, "protein_g": 5.4, "fat_g": 0.6, "fiber_g": 0.8},
            {"name_id": "Ayam bakar bumbu Padang", "name_en": "Padang grilled chicken", "weight_g": 110, "calories": 230, "carbs_g": 5.5, "protein_g": 24.0, "fat_g": 12.5, "fiber_g": 0.5},
            {"name_id": "Gulai nangka, daun singkong & sambal ijo", "name_en": "Jackfruit curry, cassava leaves & sambal", "weight_g": 90, "calories": 135, "carbs_g": 10.0, "protein_g": 3.0, "fat_g": 9.5, "fiber_g": 3.0},
        ],
    },
    {
        "id": "preset_warteg_sehat",
        "category": "main",
        "name_id": "Paket Warteg Tinggi Protein (Nasi + Telur + Tempe + Tumis Kangkung)",
        "name_en": "High-Protein Warteg Plate (Rice + Egg + Tempeh + Water Spinach)",
        "portion_id": "1 porsi",
        "portion_en": "1 plate",
        "components": [
            {"name_id": "Nasi putih", "name_en": "Cooked white rice", "weight_g": 150, "calories": 195, "carbs_g": 42.0, "protein_g": 4.0, "fat_g": 0.5, "fiber_g": 0.6},
            {"name_id": "Telur dadar warteg", "name_en": "Warteg omelette", "weight_g": 65, "calories": 135, "carbs_g": 2.0, "protein_g": 7.5, "fat_g": 10.5, "fiber_g": 0.0},
            {"name_id": "Tempe bacem / orek", "name_en": "Braised tempeh", "weight_g": 60, "calories": 130, "carbs_g": 10.0, "protein_g": 9.5, "fat_g": 5.5, "fiber_g": 2.8},
            {"name_id": "Tumis kangkung", "name_en": "Stir-fried water spinach", "weight_g": 80, "calories": 65, "carbs_g": 4.5, "protein_g": 2.4, "fat_g": 4.0, "fiber_g": 2.2},
        ],
    },
    {
        "id": "preset_ayam_geprek_nasi",
        "category": "main",
        "name_id": "Nasi Ayam Geprek + Lalapan",
        "name_en": "Smashed Fried Chicken (Ayam Geprek) + Rice",
        "portion_id": "1 porsi",
        "portion_en": "1 serving",
        "components": [
            {"name_id": "Nasi putih", "name_en": "Cooked white rice", "weight_g": 200, "calories": 260, "carbs_g": 56.0, "protein_g": 5.4, "fat_g": 0.6, "fiber_g": 0.8},
            {"name_id": "Ayam goreng tepung (geprek)", "name_en": "Crispy fried chicken", "weight_g": 120, "calories": 310, "carbs_g": 16.0, "protein_g": 22.0, "fat_g": 17.5, "fiber_g": 0.6},
            {"name_id": "Sambal bawang & lalapan", "name_en": "Garlic chili sambal & fresh veggies", "weight_g": 45, "calories": 75, "carbs_g": 4.0, "protein_g": 0.8, "fat_g": 6.2, "fiber_g": 1.4},
        ],
    },
    {
        "id": "preset_soto_ayam_nasi",
        "category": "main",
        "name_id": "Soto Ayam Lamongan + Nasi",
        "name_en": "Indonesian Chicken Soup (Soto Ayam) + Rice",
        "portion_id": "1 mangkuk + nasi",
        "portion_en": "1 bowl + rice",
        "components": [
            {"name_id": "Soto ayam (kuah, suwiran ayam, soun, kol, telur ½)", "name_en": "Soto ayam soup with chicken, glass noodles & egg", "weight_g": 320, "calories": 285, "carbs_g": 22.0, "protein_g": 20.0, "fat_g": 12.5, "fiber_g": 1.8},
            {"name_id": "Nasi putih", "name_en": "Cooked white rice", "weight_g": 150, "calories": 195, "carbs_g": 42.0, "protein_g": 4.0, "fat_g": 0.5, "fiber_g": 0.6},
        ],
    },
    {
        "id": "preset_gado_gado_lontong",
        "category": "main",
        "name_id": "Gado-Gado Lontong + Telur",
        "name_en": "Gado-Gado Peanut Salad + Rice Cake + Egg",
        "portion_id": "1 porsi",
        "portion_en": "1 plate",
        "components": [
            {"name_id": "Sayuran rebus, tahu & tempe", "name_en": "Steamed vegetables, tofu & tempeh", "weight_g": 180, "calories": 155, "carbs_g": 14.0, "protein_g": 11.5, "fat_g": 6.0, "fiber_g": 5.5},
            {"name_id": "Lontong", "name_en": "Compressed rice cake", "weight_g": 100, "calories": 135, "carbs_g": 29.0, "protein_g": 2.5, "fat_g": 0.4, "fiber_g": 0.5},
            {"name_id": "Bumbu kacang + telur rebus ½", "name_en": "Peanut sauce + half boiled egg", "weight_g": 95, "calories": 220, "carbs_g": 14.0, "protein_g": 9.0, "fat_g": 14.5, "fiber_g": 2.5},
        ],
    },
    {
        "id": "preset_nasi_goreng_telur",
        "category": "main",
        "name_id": "Nasi Goreng Kampung + Telur Ceplok",
        "name_en": "Indonesian Fried Rice (Nasi Goreng) + Fried Egg",
        "portion_id": "1 piring",
        "portion_en": "1 plate",
        "components": [
            {"name_id": "Nasi goreng", "name_en": "Indonesian fried rice", "weight_g": 260, "calories": 445, "carbs_g": 64.0, "protein_g": 11.0, "fat_g": 16.0, "fiber_g": 2.0},
            {"name_id": "Telur ceplok", "name_en": "Fried egg", "weight_g": 55, "calories": 110, "carbs_g": 0.6, "protein_g": 6.5, "fat_g": 9.0, "fiber_g": 0.0},
        ],
    },
    {
        "id": "preset_bakso_sapi",
        "category": "main",
        "name_id": "Bakso Sapi Komplit (Mie + Tahu)",
        "name_en": "Indonesian Beef Meatball Soup (Bakso)",
        "portion_id": "1 mangkuk",
        "portion_en": "1 bowl",
        "components": [
            {"name_id": "Bakso sapi (5 butir)", "name_en": "Beef meatballs (5 pcs)", "weight_g": 125, "calories": 240, "carbs_g": 11.0, "protein_g": 17.5, "fat_g": 13.5, "fiber_g": 0.5},
            {"name_id": "Mie kuning, bihun, sawi & kuah kaldu", "name_en": "Noodles, greens & beef broth", "weight_g": 240, "calories": 195, "carbs_g": 34.0, "protein_g": 6.0, "fat_g": 3.5, "fiber_g": 2.0},
        ],
    },
    {
        "id": "preset_mie_ayam_pangsit",
        "category": "main",
        "name_id": "Mie Ayam + Pangsit Rebus",
        "name_en": "Chicken Noodles (Mie Ayam) + Dumplings",
        "portion_id": "1 mangkuk",
        "portion_en": "1 bowl",
        "components": [
            {"name_id": "Mie telur + minyak ayam + sawi", "name_en": "Egg noodles, seasoned oil & greens", "weight_g": 200, "calories": 325, "carbs_g": 52.0, "protein_g": 9.0, "fat_g": 9.0, "fiber_g": 2.5},
            {"name_id": "Topping ayam kecap & pangsit rebus", "name_en": "Sweet soy chicken topping & boiled wontons", "weight_g": 95, "calories": 175, "carbs_g": 13.0, "protein_g": 15.0, "fat_g": 7.0, "fiber_g": 0.8},
        ],
    },
    {
        "id": "preset_pecel_lele_nasi",
        "category": "main",
        "name_id": "Pecel Lele + Nasi + Tempe Goreng",
        "name_en": "Fried Catfish (Pecel Lele) + Rice + Tempeh",
        "portion_id": "1 porsi",
        "portion_en": "1 serving",
        "components": [
            {"name_id": "Nasi putih", "name_en": "Cooked white rice", "weight_g": 180, "calories": 234, "carbs_g": 50.4, "protein_g": 4.9, "fat_g": 0.5, "fiber_g": 0.7},
            {"name_id": "Lele goreng (1 ekor)", "name_en": "Fried catfish (1 whole)", "weight_g": 110, "calories": 225, "carbs_g": 2.0, "protein_g": 20.0, "fat_g": 15.0, "fiber_g": 0.0},
            {"name_id": "Tempe goreng, sambal terasi & lalapan", "name_en": "Fried tempeh, shrimp-paste sambal & veggies", "weight_g": 85, "calories": 155, "carbs_g": 9.5, "protein_g": 7.5, "fat_g": 10.0, "fiber_g": 2.5},
        ],
    },
    {
        "id": "preset_sate_ayam_lontong",
        "category": "main",
        "name_id": "Sate Ayam (10 Tusuk) + Lontong",
        "name_en": "Chicken Satay (10 Skewers) + Rice Cake",
        "portion_id": "1 porsi",
        "portion_en": "1 serving",
        "components": [
            {"name_id": "Sate ayam (10 tusuk)", "name_en": "Grilled chicken satay (10 skewers)", "weight_g": 140, "calories": 265, "carbs_g": 5.0, "protein_g": 31.0, "fat_g": 13.0, "fiber_g": 0.0},
            {"name_id": "Bumbu kacang + kecap manis", "name_en": "Peanut sauce + sweet soy sauce", "weight_g": 65, "calories": 185, "carbs_g": 16.0, "protein_g": 6.5, "fat_g": 11.0, "fiber_g": 2.0},
            {"name_id": "Lontong", "name_en": "Compressed rice cake", "weight_g": 100, "calories": 135, "carbs_g": 29.0, "protein_g": 2.5, "fat_g": 0.4, "fiber_g": 0.5},
        ],
    },
    {
        "id": "preset_nasi_merah_dada_ayam",
        "category": "main",
        "name_id": "Meal Prep Diet: Nasi Merah + Dada Ayam Panggang + Brokoli",
        "name_en": "Diet Meal Prep: Brown Rice + Grilled Chicken Breast + Broccoli",
        "portion_id": "1 kotak meal prep",
        "portion_en": "1 meal prep box",
        "components": [
            {"name_id": "Nasi merah matang", "name_en": "Cooked brown rice", "weight_g": 150, "calories": 168, "carbs_g": 35.0, "protein_g": 3.9, "fat_g": 1.3, "fiber_g": 2.7},
            {"name_id": "Dada ayam panggang tanpa kulit", "name_en": "Grilled skinless chicken breast", "weight_g": 150, "calories": 248, "carbs_g": 0.0, "protein_g": 46.5, "fat_g": 5.4, "fiber_g": 0.0},
            {"name_id": "Brokoli rebus / kukus", "name_en": "Steamed broccoli", "weight_g": 100, "calories": 35, "carbs_g": 7.2, "protein_g": 2.4, "fat_g": 0.4, "fiber_g": 3.3},
        ],
    },
    {
        "id": "preset_pecel_madiun",
        "category": "main",
        "name_id": "Nasi Pecel + Telur Ceplok + Peyek",
        "name_en": "Nasi Pecel (Peanut Veggie Rice) + Fried Egg + Cracker",
        "portion_id": "1 porsi",
        "portion_en": "1 plate",
        "components": [
            {"name_id": "Nasi putih & sayuran pecel", "name_en": "White rice & steamed vegetables", "weight_g": 240, "calories": 230, "carbs_g": 48.0, "protein_g": 6.0, "fat_g": 1.0, "fiber_g": 3.5},
            {"name_id": "Bumbu pecel + rempeyek kacang", "name_en": "Pecel peanut sauce + peanut brittle", "weight_g": 75, "calories": 215, "carbs_g": 17.0, "protein_g": 7.0, "fat_g": 13.5, "fiber_g": 2.5},
            {"name_id": "Telur ceplok", "name_en": "Fried egg", "weight_g": 55, "calories": 110, "carbs_g": 0.6, "protein_g": 6.5, "fat_g": 9.0, "fiber_g": 0.0},
        ],
    },

    # === CAMILAN & JAJANAN (Snacks) ===
    {
        "id": "preset_gorengan_3pcs",
        "category": "snack",
        "name_id": "Gorengan Campur (3 Buah: Bakwan, Tahu Isi, Tempe)",
        "name_en": "Mixed Indonesian Fritters (3 pcs: Bakwan, Stuffed Tofu, Tempeh)",
        "portion_id": "3 buah",
        "portion_en": "3 pieces",
        "components": [
            {"name_id": "Bakwan sayur, tahu isi & tempe mendoan (3 pcs)", "name_en": "Vegetable fritter, stuffed tofu & fried tempeh", "weight_g": 150, "calories": 375, "carbs_g": 36.0, "protein_g": 11.5, "fat_g": 21.0, "fiber_g": 3.0},
        ],
    },
    {
        "id": "preset_siomay_bandung",
        "category": "snack",
        "name_id": "Siomay Bandung (5 Buah + Bumbu Kacang)",
        "name_en": "Bandung Steamed Fish Dumplings (Siomay, 5 pcs)",
        "portion_id": "1 porsi",
        "portion_en": "1 serving",
        "components": [
            {"name_id": "Siomay ikan, tahu, kentang & kol", "name_en": "Fish dumplings, tofu, potato & cabbage", "weight_g": 200, "calories": 250, "carbs_g": 31.0, "protein_g": 13.0, "fat_g": 8.0, "fiber_g": 2.5},
            {"name_id": "Bumbu kacang + kecap", "name_en": "Peanut sauce + sweet soy", "weight_g": 55, "calories": 150, "carbs_g": 13.0, "protein_g": 5.0, "fat_g": 9.0, "fiber_g": 1.8},
        ],
    },
    {
        "id": "preset_martabak_manis_2potong",
        "category": "snack",
        "name_id": "Martabak Manis Cokelat Keju (2 Potong)",
        "name_en": "Sweet Martabak Chocolate Cheese (2 Slices)",
        "portion_id": "2 potong",
        "portion_en": "2 slices",
        "components": [
            {"name_id": "Martabak manis cokelat keju (2 potong)", "name_en": "Sweet martabak chocolate cheese (2 slices)", "weight_g": 130, "calories": 420, "carbs_g": 54.0, "protein_g": 9.0, "fat_g": 18.5, "fiber_g": 1.5},
        ],
    },
    {
        "id": "preset_buah_potong_segar",
        "category": "snack",
        "name_id": "Buah Potong Campur (Pepaya, Melon, Semangka)",
        "name_en": "Fresh Cut Fruit Mix (Papaya, Melon, Watermelon)",
        "portion_id": "1 cup (200 g)",
        "portion_en": "1 cup (200 g)",
        "components": [
            {"name_id": "Buah potong segar campur", "name_en": "Mixed fresh cut fruit", "weight_g": 200, "calories": 76, "carbs_g": 19.0, "protein_g": 1.2, "fat_g": 0.3, "fiber_g": 2.4},
        ],
    },
    {
        "id": "preset_edamame_rebus",
        "category": "snack",
        "name_id": "Edamame Rebus (Camilan Tinggi Protein)",
        "name_en": "Boiled Edamame (High-Protein Snack)",
        "portion_id": "100 g biji",
        "portion_en": "100 g shelled",
        "components": [
            {"name_id": "Edamame rebus", "name_en": "Boiled edamame", "weight_g": 100, "calories": 121, "carbs_g": 8.9, "protein_g": 11.9, "fat_g": 5.2, "fiber_g": 5.2},
        ],
    },

    # === MINUMAN (Drinks) ===
    {
        "id": "preset_kopi_susu_gula_aren",
        "category": "drink",
        "name_id": "Es Kopi Susu Gula Aren (Regular)",
        "name_en": "Iced Palm Sugar Milk Coffee (Regular)",
        "portion_id": "1 gelas (250 ml)",
        "portion_en": "1 cup (250 ml)",
        "components": [
            {"name_id": "Es kopi susu gula aren", "name_en": "Iced palm sugar latte", "weight_g": 250, "calories": 195, "carbs_g": 26.0, "protein_g": 4.5, "fat_g": 7.5, "fiber_g": 0.0},
        ],
    },
    {
        "id": "preset_es_teh_manis",
        "category": "drink",
        "name_id": "Es Teh Manis (Gula Normal)",
        "name_en": "Sweet Iced Tea (Regular Sugar)",
        "portion_id": "1 gelas (250 ml)",
        "portion_en": "1 glass (250 ml)",
        "components": [
            {"name_id": "Es teh manis", "name_en": "Sweet iced tea", "weight_g": 250, "calories": 90, "carbs_g": 22.5, "protein_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0},
        ],
    },
    {
        "id": "preset_jus_alpukat",
        "category": "drink",
        "name_id": "Jus Alpukat + Susu Cokelat",
        "name_en": "Avocado Smoothie + Chocolate Condensed Milk",
        "portion_id": "1 gelas (300 ml)",
        "portion_en": "1 glass (300 ml)",
        "components": [
            {"name_id": "Jus alpukat dengan susu kental manis cokelat", "name_en": "Avocado juice with chocolate condensed milk", "weight_g": 300, "calories": 310, "carbs_g": 34.0, "protein_g": 4.5, "fat_g": 18.0, "fiber_g": 6.5},
        ],
    },
    {
        "id": "preset_americano_tawar",
        "category": "drink",
        "name_id": "Es Americano / Kopi Hitam Tanpa Gula",
        "name_en": "Iced Americano / Unsweetened Black Coffee",
        "portion_id": "1 gelas (250 ml)",
        "portion_en": "1 cup (250 ml)",
        "components": [
            {"name_id": "Es Americano tanpa gula", "name_en": "Unsweetened iced Americano", "weight_g": 250, "calories": 5, "carbs_g": 0.5, "protein_g": 0.3, "fat_g": 0.0, "fiber_g": 0.0},
        ],
    },
]

PRESET_BY_ID = {p["id"]: p for p in INDONESIAN_PRESETS}


def list_presets(lang: str = "id") -> list[dict]:
    is_en = lang == "en"
    out = []
    for p in INDONESIAN_PRESETS:
        comps = p["components"]
        total_cal = round(sum(c["calories"] for c in comps), 1)
        total_carbs = round(sum(c["carbs_g"] for c in comps), 1)
        total_protein = round(sum(c["protein_g"] for c in comps), 1)
        total_fat = round(sum(c["fat_g"] for c in comps), 1)
        total_fiber = round(sum(c["fiber_g"] for c in comps), 1)
        out.append({
            "id": p["id"],
            "category": p["category"],
            "name": p["name_en"] if is_en else p["name_id"],
            "alt_name": p["name_id"] if is_en else p["name_en"],
            "portion": p["portion_en"] if is_en else p["portion_id"],
            "calories": total_cal,
            "carbs_g": total_carbs,
            "protein_g": total_protein,
            "fat_g": total_fat,
            "fiber_g": total_fiber,
            "components": [
                {
                    "name": c["name_en"] if is_en else c["name_id"],
                    "weight_g": c["weight_g"],
                    "calories": c["calories"],
                    "carbs_g": c["carbs_g"],
                    "protein_g": c["protein_g"],
                    "fat_g": c["fat_g"],
                    "fiber_g": c["fiber_g"],
                }
                for c in comps
            ],
        })
    return out
