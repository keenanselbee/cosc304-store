const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('static/js/auction-audience.js','utf8');
function fixture(){
 const seat=(id,race,art)=>({race,asset:{id:art},seat:{id,space:100}});
 const seats=[seat('pictured','troll','troll-braids'),seat('spare','troll','troll-wrap'),seat('other','orc','orc-cowl')];
 const scope={customerSeats:new Map(),liveSeatOrder:seats,guestsBySeat:new Map(seats.map(s=>[s.seat.id,s])),
  stageOverflow:()=>false,races:{troll:{},orc:{}},guestArt:[],appearanceKey:p=>p.asset.id};
 vm.createContext(scope);vm.runInContext(source.slice(source.indexOf('  function customerAppearances('),source.indexOf('  function render()')),scope);
 return {scope,assign:scope.customerAppearances};
}
test('classmates use preferred seats; a real occupant keeps their seat and the classmate keeps their art',()=>{
 const {scope,assign}=fixture();
 const customer={id:'customer:1',kind:'customer',seat:0,race:'troll',present:true};
 assign([customer]);const original=scope.customerSeats.get(customer.id);
 const classmate={id:'npc:8',kind:'demo',seat:7,visual_seat:'pictured',present:true};
 assign([customer,classmate]);
 assert.equal(scope.customerSeats.get(customer.id),original);
 const moved=scope.customerSeats.get(classmate.id);
 assert.equal(moved.seat.id,'spare');assert.equal(moved.race,'troll');assert.equal(moved.replacementArt,'troll-braids');
 assign([classmate,customer]);assert.equal(scope.customerSeats.get(classmate.id),moved,'Repeated states preserve assigned seats');
});
test('pending warmup entries do not occupy seats and an available pictured seat is used',()=>{
 const {scope,assign}=fixture();const classmate={id:'npc:8',kind:'demo',seat:7,visual_seat:'pictured',present:false};
 assign([classmate]);assert.equal(scope.customerSeats.size,0);
 assign([{...classmate,present:true}]);assert.equal(scope.customerSeats.get(classmate.id).seat.id,'pictured');
});
