import io
import csv
from flask import Flask, render_template, request, jsonify, make_response
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date

app = Flask(__name__)

# ==========================================
# SETUP DATABASE MySQL
# ==========================================
# Ganti 'root:@localhost/ppic_mes' jika password/nama database Anda berbeda
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:@localhost/ppic_mes'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ==========================================
# STRUKTUR DATABASE & MODEL
# ==========================================
class Users(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True)
    password = db.Column(db.String(50))
    role = db.Column(db.String(20)) # 'Admin' atau 'Operator'
    pos_kerja = db.Column(db.String(50)) 

class MasterData(db.Model):
    part_number = db.Column(db.String(50), primary_key=True)
    part_name = db.Column(db.String(100))
    customer = db.Column(db.String(100))
    kode_routing = db.Column(db.Integer, default=1)

class DataSTO(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.now)
    no_palet = db.Column(db.String(50))
    part_number = db.Column(db.String(50))
    part_name = db.Column(db.String(100))
    customer = db.Column(db.String(100))
    no_lot = db.Column(db.String(50))
    qty = db.Column(db.Float)
    nama_petugas = db.Column(db.String(100))
    status_barang = db.Column(db.String(50)) 
    pos_kerja = db.Column(db.String(50))     
    qty_ng = db.Column(db.Float, default=0.0)

class PlanDelivery(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tanggal = db.Column(db.Date)
    part_number = db.Column(db.String(50))
    part_name = db.Column(db.String(100))
    customer = db.Column(db.String(100))
    qty_plan = db.Column(db.Float)

# ==========================================
# INISIALISASI DATABASE & AKUN OTOMATIS
# ==========================================
with app.app_context():
    db.create_all()
    if not Users.query.first():
        db.session.add(Users(username='000', password='000', role='Admin', pos_kerja='ALL'))
        db.session.add(Users(username='001', password='001', role='Operator', pos_kerja='APRON'))
        db.session.add(Users(username='002', password='002', role='Operator', pos_kerja='SPINCAST'))
        db.session.add(Users(username='003', password='003', role='Operator', pos_kerja='BARITORI'))
        db.session.add(Users(username='004', password='004', role='Operator', pos_kerja='GAIKAN JIKITAN'))
        db.session.add(Users(username='005', password='005', role='Operator', pos_kerja='PAINTING DISK'))
        db.session.add(Users(username='006', password='006', role='Operator', pos_kerja='PAINTING CED'))
        db.session.add(Users(username='007', password='007', role='Operator', pos_kerja='PACKING CASTING'))
        db.session.add(Users(username='008', password='008', role='Operator', pos_kerja='MACHINING'))
        db.session.commit()

# ==========================================
# LOGIKA RUTE DINAMIS (5 JALUR)
# ==========================================
ROUTING_LOGIC = {
    1: { "SPINCAST": "WIP MACHINING", "MACHINING": "FINISHGOODS MACHINING" },
    2: { "APRON": "WIP BARITORI", "BARITORI": "WIP MACHINING", "MACHINING": "FINISHGOODS MACHINING" },
    3: { "APRON": "WIP BARITORI", "BARITORI": "WIP PAINTING DISK", "PAINTING DISK": "WIP MACHINING", "MACHINING": "FINISHGOODS MACHINING" },
    4: { "APRON": "WIP BARITORI", "BARITORI": "WIP PACKING CASTING", "PACKING CASTING": "FINISHGOODS CASTING" },
    5: { "APRON": "WIP BARITORI", "BARITORI": "WIP GAIKAN JIKITAN", "GAIKAN JIKITAN": "WIP PAINTING CED", "PAINTING CED": "FINISHGOODS CASTING" }
}

@app.route('/')
def index():
    return render_template('index.html')

# ==========================================
# API ENDPOINTS
# ==========================================
@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    user = Users.query.filter_by(username=data['username'], password=data['password']).first()
    if user:
        return jsonify({'status': 'success', 'role': user.role, 'pos_kerja': user.pos_kerja})
    return jsonify({'status': 'error', 'message': '❌ Username atau Password salah!'})

@app.route('/api/add_plan', methods=['POST'])
def add_plan():
    data = request.json
    try:
        tgl_obj = datetime.strptime(data['tanggal'], '%Y-%m-%d').date()
        existing_plan = PlanDelivery.query.filter_by(tanggal=tgl_obj, part_number=data['partNumber']).first()
        if existing_plan: existing_plan.qty_plan += float(data['qtyPlan'])
        else: db.session.add(PlanDelivery(tanggal=tgl_obj, part_number=data['partNumber'], part_name=data['partName'], customer=data['customer'], qty_plan=float(data['qtyPlan'])))
        db.session.commit(); return jsonify({'status': 'success', 'message': '✅ Rencana Delivery Tersimpan!'})
    except Exception as e: db.session.rollback(); return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/get_plan', methods=['GET'])
def get_plan():
    try:
        plans = PlanDelivery.query.order_by(PlanDelivery.tanggal.asc()).all()
        actuals = DataSTO.query.filter_by(pos_kerja="WAREHOUSE").all()
        actual_dict = {}
        for a in actuals:
            key = f"{a.timestamp.strftime('%Y-%m-%d')}_{a.part_number}"
            actual_dict[key] = actual_dict.get(key, 0) + abs(a.qty)
        result = [{"id": p.id, "tanggal": p.tanggal.strftime('%Y-%m-%d'), "partNumber": p.part_number, "partName": p.part_name, "customer": p.customer, "qtyPlan": p.qty_plan, "qtyActual": actual_dict.get(f"{p.tanggal.strftime('%Y-%m-%d')}_{p.part_number}", 0), "balance": p.qty_plan - actual_dict.get(f"{p.tanggal.strftime('%Y-%m-%d')}_{p.part_number}", 0)} for p in plans]
        return jsonify(result)
    except Exception as e: return jsonify({"error": str(e)}), 500

@app.route('/api/delete_plan', methods=['POST'])
def delete_plan():
    try:
        plan = PlanDelivery.query.get(request.json.get('id'))
        if plan: db.session.delete(plan); db.session.commit(); return jsonify({'status': 'success'})
        return jsonify({'status': 'error', 'message': 'Plan tidak ditemukan'})
    except Exception as e: db.session.rollback(); return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/export_csv')
def export_csv():
    try:
        records = DataSTO.query.order_by(DataSTO.timestamp.desc()).all()
        output = io.StringIO(); writer = csv.writer(output)
        writer.writerow(['ID', 'Waktu Transaksi', 'No Palet', 'Part Number', 'Part Name', 'Customer', 'No Lot', 'Qty (OK)', 'Operator', 'Status Barang', 'Pos Kerja', 'Qty (NG)'])
        for r in records: writer.writerow([r.id, r.timestamp.strftime('%Y-%m-%d %H:%M:%S'), r.no_palet, r.part_number, r.part_name, r.customer, r.no_lot, r.qty, r.nama_petugas, r.status_barang, r.pos_kerja, r.qty_ng])
        output.seek(0); response = make_response(output.getvalue())
        response.headers["Content-Disposition"] = f"attachment; filename=Laporan_MES_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
        response.headers["Content-type"] = "text/csv"
        return response
    except Exception as e: return str(e), 500

@app.route('/api/get_master_data', methods=['GET'])
def get_master_data():
    return jsonify([{"partNumber": m.part_number, "partName": m.part_name, "customer": m.customer, "kodeRouting": m.kode_routing} for m in MasterData.query.all()])

@app.route('/api/add_master_data', methods=['POST'])
def add_master_data():
    data = request.json
    try:
        if MasterData.query.filter_by(part_number=data['partNumber']).first(): return jsonify({'status': 'error', 'message': '❌ Part Number sudah terdaftar!'})
        db.session.add(MasterData(part_number=data['partNumber'].strip().upper(), part_name=data['partName'].strip().upper(), customer=data['customer'].strip(), kode_routing=int(data['kodeRouting'])))
        db.session.commit(); return jsonify({'status': 'success', 'message': '✅ Master Data berhasil ditambahkan!'})
    except Exception as e: db.session.rollback(); return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/delete_master_data', methods=['POST'])
def delete_master_data():
    try:
        master = MasterData.query.filter_by(part_number=request.json.get('partNumber')).first()
        if master: db.session.delete(master); db.session.commit(); return jsonify({'status': 'success'})
        return jsonify({'status': 'error'})
    except Exception as e: db.session.rollback(); return jsonify({'status': 'error'}), 500

@app.route('/api/cek_master_data', methods=['POST'])
def cek_master_data():
    part = MasterData.query.filter_by(part_number=request.json.get('partNum', '').strip().upper()).first()
    return jsonify({'partName': part.part_name, 'customer': part.customer, 'kodeRouting': part.kode_routing} if part else None)

@app.route('/api/cek_lot', methods=['POST'])
def cek_lot():
    no_lot = request.json.get('noLot', '').strip()
    total_qty = db.session.query(db.func.sum(DataSTO.qty)).filter(DataSTO.no_lot == no_lot).scalar()
    if not total_qty or total_qty <= 0: return jsonify({'error': 'NOT_FOUND', 'message': '❌ Lot kosong atau tidak ditemukan!'})
        
    ref_data = DataSTO.query.filter_by(no_lot=no_lot).order_by(DataSTO.id.desc()).first()
    records = DataSTO.query.filter_by(part_number=ref_data.part_number).order_by(DataSTO.id.asc()).all()
    lot_qtys, lot_statuses, lot_first_seen = {}, {}, {}
    for r in records:
        lot = r.no_lot; qty = r.qty
        lot_qtys[lot] = lot_qtys.get(lot, 0) + qty
        if qty > 0 and "DELIVERED" not in r.status_barang: lot_statuses[lot] = r.status_barang
        if lot not in lot_first_seen: lot_first_seen[lot] = r.timestamp
            
    active_lots = [{'lot': lot, 'first_seen': lot_first_seen[lot]} for lot, qty in lot_qtys.items() if qty > 0 and lot_statuses.get(lot) == ref_data.status_barang]
    active_lots.sort(key=lambda x: x['first_seen'])
    
    if active_lots and active_lots[0]['lot'] != no_lot: return jsonify({'error': 'FIFO_VIOLATION', 'message': f"⚠️ ALARM FIFO!\n\nAnda tidak bisa memproses Lot '{no_lot}'.\nHarap habiskan Lot lama '{active_lots[0]['lot']}' terlebih dahulu!"})
    return jsonify({'noPalet': ref_data.no_palet, 'partNumber': ref_data.part_number, 'partName': ref_data.part_name, 'customer': ref_data.customer, 'noLot': ref_data.no_lot, 'currentQty': total_qty, 'statusBarang': ref_data.status_barang})

@app.route('/api/proses_produksi', methods=['POST'])
def proses_produksi():
    try:
        for item in request.json:
            pos_kerja = item['posKerja'].upper() 
            master = MasterData.query.filter_by(part_number=item['partNumber']).first()
            status_selanjutnya = ROUTING_LOGIC.get(master.kode_routing if master else 1, ROUTING_LOGIC[1]).get(pos_kerja, "ERROR_ROUTE")
            if pos_kerja not in ["SPINCAST", "APRON"]: db.session.add(DataSTO(timestamp=datetime.now(), no_palet=item['noPalet'], part_number=item['partNumber'], part_name=item['partName'], customer=item['customer'], no_lot=item['wipNoLot'], qty=-(float(item['qtyOK'])+float(item['qtyNG'])), nama_petugas=item['namaPetugas'], pos_kerja=pos_kerja, status_barang=item['statusWipLama']))
            db.session.add(DataSTO(timestamp=datetime.now(), no_palet=item['noPalet'], part_number=item['partNumber'], part_name=item['partName'], customer=item['customer'], no_lot=item['fgNoLot'], qty=float(item['qtyOK']), nama_petugas=item['namaPetugas'], pos_kerja=pos_kerja, status_barang=status_selanjutnya, qty_ng=float(item['qtyNG'])))
        db.session.commit(); return jsonify({'status': 'success', 'message': '✅ Proses Berhasil!'})
    except Exception as e: db.session.rollback(); return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/delivery', methods=['POST'])
def delivery():
    try:
        for item in request.json: db.session.add(DataSTO(no_palet=item['noPalet'], part_number=item['partNumber'], part_name=item['partName'], customer=item['customer'], no_lot=item['noLot'], qty=item['qtyLot'], nama_petugas=item['namaPetugas'], pos_kerja="WAREHOUSE", status_barang="DELIVERED FG"))
        db.session.commit(); return jsonify({'status': 'success', 'message': '✅ Delivery Sukses!'})
    except Exception as e: db.session.rollback(); return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/get_dashboard_data', methods=['GET'])
def get_dashboard_data():
    try:
        records = DataSTO.query.order_by(DataSTO.timestamp.asc()).all()
        total_qty_ng = 0; qty_per_pallet = {}; qty_per_lot = {}; qty_per_customer = {}; wip_details = {}; total_wip = 0; total_fg = 0
        wip_baritori = 0; wip_painting_ced = 0; wip_gaikan_jikitan = 0; wip_painting_disk = 0; wip_machining = 0; wip_packing_casting = 0
        
        plan_by_date = {}; actual_by_date = {}
        for p in PlanDelivery.query.all(): plan_by_date[p.tanggal.strftime('%Y-%m-%d')] = plan_by_date.get(p.tanggal.strftime('%Y-%m-%d'), 0) + p.qty_plan
            
        for row in records:
            qty_ok = row.qty; qty_ng = row.qty_ng; status_barang = row.status_barang; no_lot = row.no_lot
            qty_per_pallet[row.no_palet] = qty_per_pallet.get(row.no_palet, 0) + qty_ok
            qty_per_lot[no_lot] = qty_per_lot.get(no_lot, 0) + qty_ok
            total_qty_ng += qty_ng
            qty_per_customer[row.customer] = qty_per_customer.get(row.customer, 0) + qty_ok
            
            if "WIP" in status_barang: 
                total_wip += qty_ok
                if "BARITORI" in status_barang: wip_baritori += qty_ok
                elif "PAINTING CED" in status_barang: wip_painting_ced += qty_ok
                elif "GAIKAN JIKITAN" in status_barang: wip_gaikan_jikitan += qty_ok
                elif "PAINTING DISK" in status_barang: wip_painting_disk += qty_ok
                elif "MACHINING" in status_barang: wip_machining += qty_ok
                elif "PACKING CASTING" in status_barang: wip_packing_casting += qty_ok
                
            elif "FINISHGOODS" in status_barang or "DELIVERED" in status_barang: 
                total_fg += qty_ok
            
            if no_lot not in wip_details: wip_details[no_lot] = {'qty': 0, 'first_seen': row.timestamp, 'part': row.part_name, 'status': status_barang}
            wip_details[no_lot]['qty'] += qty_ok
            if qty_ok > 0: wip_details[no_lot]['status'] = status_barang
            
            if row.pos_kerja == "WAREHOUSE":
                tgl = row.timestamp.strftime('%Y-%m-%d')
                actual_by_date[tgl] = actual_by_date.get(tgl, 0) + abs(row.qty)

        all_dates = set(list(plan_by_date.keys()) + list(actual_by_date.keys()))
        sorted_dates = sorted(list(all_dates))[-7:] 
        
        chart_labels_deliv = [datetime.strptime(d, '%Y-%m-%d').strftime('%d %b') for d in sorted_dates]
        chart_plan_data = [plan_by_date.get(d, 0) for d in sorted_dates]
        chart_actual_data = [actual_by_date.get(d, 0) for d in sorted_dates]

        last_records = [[r.timestamp.strftime("%H:%M"), r.part_name, r.qty, r.qty_ng, r.status_barang] for r in DataSTO.query.order_by(DataSTO.timestamp.desc()).limit(5).all()]
        
        active_wip_list = []
        active_fg_list = [] 
        
        for lot, d in wip_details.items():
            if d['qty'] > 0:
                item_data = {'waktu': d['first_seen'].strftime("%d-%m %H:%M"), 'part': d['part'], 'lot': lot, 'qty': d['qty'], 'status': d['status'], 'raw_time': d['first_seen']}
                if 'WIP' in d['status']:
                    active_wip_list.append(item_data)
                elif 'FINISHGOODS' in d['status']: 
                    active_fg_list.append(item_data)
                    
        active_wip_list.sort(key=lambda x: x['raw_time'])
        active_fg_list.sort(key=lambda x: x['raw_time'])

        return jsonify({ 
            "totalPalet": sum(1 for v in qty_per_pallet.values() if v > 0), "totalLot": sum(1 for v in qty_per_lot.values() if v > 0), 
            "totalWIP": total_wip, "totalFG": total_fg, "totalQty": total_wip+total_fg, "totalNG": total_qty_ng, 
            "wipBaritori": wip_baritori, "wipPaintingCED": wip_painting_ced, "wipGaikanJikitan": wip_gaikan_jikitan,
            "wipPaintingDisk": wip_painting_disk, "wipMachining": wip_machining, "wipPackingCasting": wip_packing_casting,
            "lastRecords": last_records, 
            "activeWips": active_wip_list, 
            "activeFgs": active_fg_list, 
            "fifoQueue": active_wip_list, 
            "chartData": {"labels": [k for k, v in qty_per_customer.items() if v > 0], "values": [v for v in qty_per_customer.values() if v > 0]},
            "deliveryChart": {"labels": chart_labels_deliv, "planData": chart_plan_data, "actualData": chart_actual_data}
        })
    except Exception as e: return jsonify({"error": str(e)})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)